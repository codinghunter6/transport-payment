"""
Lock Expiry Task
================
Called by Celery beat (or scheduled apply_async) when a seat lock TTL is about
to expire and the booking is still in SEAT_LOCKED / PAYMENT_PENDING state.
Releases the seat back to inventory and marks the booking as PAYMENT_FAILED.

In practice, Redis TTL handles the Redis key expiry automatically.
This task handles the PostgreSQL available_seats re-increment for bookings
that were locked but never paid.
"""

import logging
from datetime import datetime, timedelta, timezone

from app.core.database import SessionLocal
from app.models.booking import Booking, BookingStatus
from app.tasks.celery_app import celery_app

logger = logging.getLogger(__name__)


@celery_app.task(name="app.tasks.lock_expiry.release_expired_locks")
def release_expired_locks() -> dict:
    """
    Finds bookings stuck in SEAT_LOCKED or PAYMENT_PENDING for more than 12 minutes
    (2 minutes past the 10-minute Redis TTL) and releases their seats.
    """
    db = SessionLocal()
    released = 0
    try:
        cutoff = datetime.now(timezone.utc) - timedelta(minutes=12)
        stale = (
            db.query(Booking)
            .filter(
                Booking.status.in_([BookingStatus.SEAT_LOCKED, BookingStatus.PAYMENT_PENDING]),
                Booking.updated_at <= cutoff,
            )
            .all()
        )

        for booking in stale:
            try:
                # Re-increment available_seats in PostgreSQL
                inv = booking.seat_inventory
                if inv:
                    inv.available_seats = min(inv.available_seats + 1, inv.total_seats)

                booking.status = BookingStatus.PAYMENT_FAILED
                released += 1
                logger.info(
                    "Released expired lock for booking %s (stale since %s)",
                    booking.id,
                    booking.updated_at,
                )
            except Exception as exc:
                logger.error("Failed to release booking %s: %s", booking.id, exc)

        db.commit()
        return {"released": released}

    except Exception:
        db.rollback()
        logger.exception("Lock expiry task crashed")
        raise
    finally:
        db.close()
