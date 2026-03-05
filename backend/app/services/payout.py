"""
Payout Service
==============
Handles Stripe Connect transfers to operators/drivers after trip completion.
Payouts are scheduled at trip departure time and processed by a Celery task.
"""

import logging
from datetime import datetime, timezone

import stripe
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.stripe_client import stripe  # noqa: F811
from app.models.payout import Payout, PayoutStatus

logger = logging.getLogger(__name__)


class PayoutService:
    def __init__(self, db: Session):
        self.db = db

    def process_payout(self, payout: Payout) -> Payout:
        """
        Executes a Stripe Connect transfer for a scheduled payout.
        Called by the Celery process_payouts task after the trip is completed.
        """
        if payout.status != PayoutStatus.SCHEDULED:
            logger.warning(
                "Skipping payout %s — status is %s, expected SCHEDULED",
                payout.id,
                payout.status,
            )
            return payout

        payout.status = PayoutStatus.PROCESSING
        self.db.commit()

        try:
            transfer = stripe.Transfer.create(
                amount=int(payout.amount * 100),  # cents
                currency=payout.currency.lower(),
                destination=payout.operator.stripe_account_id,
                transfer_group=str(payout.booking_id),
                metadata={
                    "payout_id": str(payout.id),
                    "booking_id": str(payout.booking_id),
                    "operator_id": str(payout.operator_id),
                },
            )
            payout.stripe_transfer_id = transfer.id
            payout.status = PayoutStatus.PAID
            payout.paid_at = datetime.now(timezone.utc)
            self.db.commit()

            logger.info(
                "Payout %s completed: transfer %s to operator %s for booking %s",
                payout.id,
                transfer.id,
                payout.operator_id,
                payout.booking_id,
            )

        except stripe.StripeError as exc:
            payout.status = PayoutStatus.FAILED
            payout.failure_reason = str(exc.user_message)
            self.db.commit()
            logger.exception(
                "Payout %s failed for operator %s booking %s",
                payout.id,
                payout.operator_id,
                payout.booking_id,
            )
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Payout transfer failed: {exc.user_message}",
            ) from exc

        return payout

    def get_due_payouts(self) -> list[Payout]:
        """Returns all payouts that are scheduled and past their scheduled_at time."""
        now = datetime.now(timezone.utc)
        return (
            self.db.query(Payout)
            .filter(
                Payout.status == PayoutStatus.SCHEDULED,
                Payout.scheduled_at <= now,
            )
            .all()
        )

    def cancel_payout(self, payout: Payout) -> Payout:
        """
        Cancels a payout that has not yet been processed.
        Used when a booking is cancelled before the trip.
        """
        if payout.status not in (PayoutStatus.SCHEDULED,):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot cancel payout in status {payout.status}",
            )
        payout.status = PayoutStatus.CANCELLED
        self.db.commit()
        logger.info("Payout %s cancelled for booking %s", payout.id, payout.booking_id)
        return payout
