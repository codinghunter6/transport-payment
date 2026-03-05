"""
Notification Outbox Worker
==========================
Polls the notification_outbox table for PENDING records every 30 seconds.
Dispatches via the NotificationService and marks records SENT or increments retry_count.
Records with retry_count >= 3 are marked FAILED and not retried.
"""

import logging

from app.core.database import SessionLocal
from app.models.notification import NotificationOutbox, NotificationStatus
from app.services.notification import dispatch
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)

MAX_RETRIES = 3


@celery_app.task(name="app.tasks.notification.process_notification_outbox")
def process_notification_outbox() -> dict:
    db = SessionLocal()
    sent = 0
    failed = 0
    try:
        pending = (
            db.query(NotificationOutbox)
            .filter(
                NotificationOutbox.status == NotificationStatus.PENDING,
                NotificationOutbox.retry_count < MAX_RETRIES,
            )
            .order_by(NotificationOutbox.created_at)
            .limit(100)
            .all()
        )

        for record in pending:
            try:
                dispatch(record)
                record.status = NotificationStatus.SENT
                record.error_message = None
                sent += 1
            except Exception as exc:
                record.retry_count += 1
                record.error_message = str(exc)[:1000]
                if record.retry_count >= MAX_RETRIES:
                    record.status = NotificationStatus.FAILED
                    logger.error(
                        "Notification %s permanently failed after %d retries: %s",
                        record.id,
                        MAX_RETRIES,
                        exc,
                    )
                    failed += 1
                else:
                    logger.warning(
                        "Notification %s retry %d/%d: %s",
                        record.id,
                        record.retry_count,
                        MAX_RETRIES,
                        exc,
                    )

        db.commit()
        logger.info("Notification outbox: sent=%d failed=%d", sent, failed)
        return {"sent": sent, "failed": failed}

    except Exception:
        db.rollback()
        logger.exception("Notification outbox worker crashed")
        raise
    finally:
        db.close()
