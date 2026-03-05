"""
Payout Worker
=============
Runs every 5 minutes. Processes all Payout records where:
  - status = SCHEDULED
  - scheduled_at <= now (trip has departed / completed)
"""

import logging

from app.core.database import SessionLocal
from app.services.payout import PayoutService
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.payout.process_due_payouts")
def process_due_payouts() -> dict:
    db = SessionLocal()
    processed = 0
    failed = 0
    try:
        payout_service = PayoutService(db)
        due = payout_service.get_due_payouts()

        for payout in due:
            try:
                payout_service.process_payout(payout)
                processed += 1
            except Exception as exc:
                failed += 1
                logger.error("Payout %s failed: %s", payout.id, exc)

        logger.info("Payout worker: processed=%d failed=%d", processed, failed)
        return {"processed": processed, "failed": failed}

    except Exception:
        db.rollback()
        logger.exception("Payout worker crashed")
        raise
    finally:
        db.close()
