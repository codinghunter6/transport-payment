"""
Cancellation & Refund Service
==============================
Enforces time-based cancellation policies:
  > 24h before departure  →  100% refund
  2–24h before departure  →  50% refund
  < 2h before departure   →  No refund

After refund, releases seat back to inventory and queues notification.
"""

import logging
from datetime import datetime, timedelta, timezone
from decimal import Decimal

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.models.booking import Booking, BookingStatus
from app.models.notification import NotificationChannel, NotificationOutbox, NotificationStatus
from app.services.inventory import InventoryService
from app.services.payment import PaymentService
from app.services.payout import PayoutService

logger = logging.getLogger(__name__)


class CancellationPolicy:
    FULL_REFUND_HOURS = 24
    PARTIAL_REFUND_HOURS = 2
    PARTIAL_REFUND_PERCENT = Decimal("0.50")

    @staticmethod
    def compute_refund(total_amount: Decimal, departure_at: datetime) -> tuple[Decimal, str]:
        """
        Returns (refund_amount, policy_label).
        departure_at must be timezone-aware.
        """
        now = datetime.now(timezone.utc)
        hours_until = (departure_at - now).total_seconds() / 3600

        if hours_until > CancellationPolicy.FULL_REFUND_HOURS:
            return total_amount, "Full refund (> 24h before departure)"
        elif hours_until > CancellationPolicy.PARTIAL_REFUND_HOURS:
            partial = (total_amount * CancellationPolicy.PARTIAL_REFUND_PERCENT).quantize(
                Decimal("0.01")
            )
            return partial, "50% refund (2–24h before departure)"
        else:
            return Decimal("0.00"), "No refund (< 2h before departure)"


class CancellationService:
    def __init__(self, db: Session, redis):
        self.db = db
        self.redis = redis
        self.payment = PaymentService(db)
        self.inventory = InventoryService(db, redis)
        self.payout_service = PayoutService(db)

    async def cancel_booking(self, booking_id, requested_by_passenger: bool = True) -> Booking:
        booking = self.db.query(Booking).filter_by(id=booking_id).first()
        if not booking:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

        if booking.status not in (
            BookingStatus.CONFIRMED,
            BookingStatus.SEAT_LOCKED,
            BookingStatus.PAYMENT_PENDING,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot cancel a booking in status {booking.status}",
            )

        meta = booking.meta or {}
        departure_str = meta.get("departure_at")
        try:
            departure_at = datetime.fromisoformat(departure_str).replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            departure_at = datetime.now(timezone.utc) + timedelta(hours=999)

        # Determine refund amount based on policy
        refund_amount, policy_label = CancellationPolicy.compute_refund(
            booking.total_amount or Decimal("0"), departure_at
        )

        # Issue Stripe refund if payment was charged
        if (
            booking.status == BookingStatus.CONFIRMED
            and refund_amount > Decimal("0")
            and booking.payment_transaction
        ):
            self.payment.issue_refund(
                booking=booking,
                refund_amount=refund_amount,
                reason="requested_by_customer" if requested_by_passenger else "fraudulent",
            )

        # Release seat back to inventory
        await self.inventory.release_seat(
            seat_inventory_id=booking.seat_inventory_id,
            seat_number=booking.seat_number,
            booking_id=str(booking.id),
        )

        # Cancel any pending payout
        if booking.payout and booking.payout.status.value in ("SCHEDULED",):
            self.payout_service.cancel_payout(booking.payout)

        # Advance status
        booking.status = (
            BookingStatus.REFUNDED if refund_amount > Decimal("0") else BookingStatus.CANCELLED
        )

        # Queue cancellation notification
        passenger = booking.passenger
        payload = {
            "booking_id": str(booking.id),
            "passenger_name": passenger.full_name,
            "route": meta.get("route_description", ""),
            "departure_at": meta.get("departure_at", ""),
            "refund_amount": str(refund_amount),
            "refund_policy": policy_label,
            "currency": booking.currency,
            "subject": "Your Booking Has Been Cancelled",
        }
        self.db.add(
            NotificationOutbox(
                booking_id=booking.id,
                channel=NotificationChannel.EMAIL,
                status=NotificationStatus.PENDING,
                recipient=passenger.email,
                template="booking_cancelled_refunded.html",
                payload=payload,
            )
        )
        if passenger.phone:
            self.db.add(
                NotificationOutbox(
                    booking_id=booking.id,
                    channel=NotificationChannel.SMS,
                    status=NotificationStatus.PENDING,
                    recipient=passenger.phone,
                    payload={
                        **payload,
                        "message": (
                            f"Booking #{str(booking.id)[:8].upper()} cancelled. "
                            f"Refund: {booking.currency} {refund_amount}. {policy_label}."
                        ),
                    },
                )
            )

        self.db.commit()
        logger.info(
            "Booking %s cancelled — status=%s refund=%s policy=%s",
            booking.id,
            booking.status,
            refund_amount,
            policy_label,
        )
        return booking
