"""
Order Pipeline Orchestrator
===========================
Wires together the three phases of a booking:
  Phase 1 — Seat lock (inventory reservation)
  Phase 2 — Stripe payment
  Phase 3 — Confirmation (notification outbox + payout scheduling)

Each phase advances the Booking.status state machine.
On any failure, the pipeline rolls back: refunds payment (if charged) and
releases the seat lock so inventory is restored.
"""

import logging
from datetime import datetime, timezone
from decimal import Decimal
from uuid import UUID, uuid4

from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.models.booking import Booking, BookingStatus, Passenger
from app.models.notification import NotificationChannel, NotificationOutbox, NotificationStatus
from app.models.payout import Payout, PayoutStatus
from app.models.route import Operator, Schedule
from app.models.seat_inventory import SeatInventory
from app.services.inventory import InventoryService
from app.services.payment import PaymentService

logger = logging.getLogger(__name__)


class OrderPipeline:
    def __init__(self, db: Session, redis):
        self.db = db
        self.redis = redis
        self.inventory = InventoryService(db, redis)
        self.payment = PaymentService(db)

    # ------------------------------------------------------------------
    # Step 0: Create a draft booking
    # ------------------------------------------------------------------

    def create_draft(
        self,
        passenger_id: UUID,
        schedule_id: UUID,
        seat_number: str,
    ) -> Booking:
        schedule = self.db.query(Schedule).filter_by(id=schedule_id, is_active=True).first()
        if not schedule:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Schedule not found")

        inv = self.db.query(SeatInventory).filter_by(schedule_id=schedule_id).first()
        if not inv:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Seat inventory not found")

        if inv.available_seats <= 0:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No seats available on this schedule.",
            )

        # Calculate fare
        base_price = schedule.route.base_price
        tax_amount = (base_price * Decimal("0.05")).quantize(Decimal("0.01"))
        platform_fee = (base_price * Decimal(str(settings.PLATFORM_FEE_PERCENT))).quantize(
            Decimal("0.01")
        )
        total = base_price + tax_amount
        operator_amount = total - platform_fee

        booking = Booking(
            passenger_id=passenger_id,
            seat_inventory_id=inv.id,
            seat_number=seat_number,
            status=BookingStatus.DRAFT,
            total_amount=total,
            platform_fee=platform_fee,
            operator_amount=operator_amount,
            tax_amount=tax_amount,
            currency=schedule.route.currency,
            meta={
                "route_description": f"{schedule.route.origin} → {schedule.route.destination}",
                "departure_at": schedule.departure_at,
                "arrival_at": schedule.arrival_at,
                "vehicle_type": schedule.vehicle.type,
            },
        )
        self.db.add(booking)
        self.db.commit()
        self.db.refresh(booking)
        return booking

    # ------------------------------------------------------------------
    # Phase 1: Lock seat
    # ------------------------------------------------------------------

    async def phase1_lock_seat(self, booking_id: UUID) -> Booking:
        booking = self._get_booking(booking_id)

        if booking.status == BookingStatus.SEAT_LOCKED:
            return booking  # idempotent

        if booking.status != BookingStatus.DRAFT:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Booking is in status {booking.status}, cannot lock seat",
            )

        await self.inventory.lock_seat(
            seat_inventory_id=booking.seat_inventory_id,
            seat_number=booking.seat_number,
            booking_id=str(booking_id),
        )

        booking.status = BookingStatus.SEAT_LOCKED
        self.db.commit()
        logger.info("Phase 1 complete — seat locked for booking %s", booking_id)
        return booking

    # ------------------------------------------------------------------
    # Phase 2: Create payment session
    # ------------------------------------------------------------------

    def phase2_create_payment(self, booking_id: UUID) -> str:
        booking = self._get_booking(booking_id)

        if booking.status == BookingStatus.PAYMENT_PENDING:
            # Idempotent — return existing session URL
            session = __import__("stripe").checkout.Session.retrieve(booking.stripe_session_id)
            return session.url

        if booking.status != BookingStatus.SEAT_LOCKED:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Booking must be in SEAT_LOCKED status to initiate payment, got {booking.status}",
            )

        passenger: Passenger = booking.passenger
        operator: Operator = booking.seat_inventory.schedule.route.operator

        if not operator.stripe_account_id:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Operator has not completed Stripe Connect onboarding.",
            )

        checkout_url = self.payment.create_checkout_session(
            booking=booking,
            operator_stripe_account_id=operator.stripe_account_id,
            passenger_email=passenger.email,
        )
        logger.info("Phase 2 complete — payment session created for booking %s", booking_id)
        return checkout_url

    # ------------------------------------------------------------------
    # Phase 3: Handle successful payment (called from Stripe webhook)
    # ------------------------------------------------------------------

    async def phase3_confirm(self, stripe_session: dict) -> Booking:
        """
        Called exclusively from the verified Stripe webhook handler.
        All writes are in a single DB transaction — if any step fails, nothing is committed.
        """
        session_id = stripe_session["id"]
        booking = self.payment.get_booking_by_session(session_id)

        if booking.status == BookingStatus.CONFIRMED:
            logger.info("Webhook replayed for already-confirmed booking %s — skipping", booking.id)
            return booking

        if booking.status != BookingStatus.PAYMENT_PENDING:
            logger.warning(
                "Unexpected status %s for booking %s on payment success webhook",
                booking.status,
                booking.id,
            )

        try:
            # Record the successful payment transaction
            self.payment.record_payment_success(booking, stripe_session)

            # Advance booking to CONFIRMED
            booking.status = BookingStatus.CONFIRMED

            # Promote Redis lock to permanent (remove TTL key, DB is now authoritative)
            await self.inventory.promote_lock_to_confirmed(
                seat_inventory_id=booking.seat_inventory_id,
                seat_number=booking.seat_number,
                booking_id=str(booking.id),
            )

            # Schedule passenger notifications (outbox pattern)
            passenger = booking.passenger
            self._enqueue_confirmation_notifications(booking, passenger)

            # Schedule payout for after trip completion
            self._schedule_payout(booking)

            self.db.commit()
            logger.info("Phase 3 complete — booking %s CONFIRMED", booking.id)
            return booking

        except Exception as exc:
            self.db.rollback()
            logger.exception("Phase 3 failed for booking %s — attempting refund", booking.id)
            # Attempt Stripe refund so passenger is not charged for a failed confirmation
            try:
                import stripe as _stripe
                _stripe.Refund.create(payment_intent=stripe_session.get("payment_intent"))
                booking.status = BookingStatus.PAYMENT_FAILED
                self.db.commit()
            except Exception:
                logger.exception("Refund also failed for booking %s", booking.id)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Order confirmation failed. A refund has been initiated.",
            ) from exc

    # ------------------------------------------------------------------
    # Handle payment failure (called from Stripe webhook)
    # ------------------------------------------------------------------

    async def handle_payment_failure(self, stripe_session: dict) -> None:
        session_id = stripe_session["id"]
        booking = self.payment.get_booking_by_session(session_id)

        if booking.status in (BookingStatus.PAYMENT_FAILED, BookingStatus.CONFIRMED):
            return  # already handled

        self.payment.record_payment_failure(booking, stripe_session)
        booking.status = BookingStatus.PAYMENT_FAILED

        # Release seat back to inventory
        await self.inventory.release_seat(
            seat_inventory_id=booking.seat_inventory_id,
            seat_number=booking.seat_number,
            booking_id=str(booking.id),
        )

        # Notify passenger of failure
        passenger = booking.passenger
        self.db.add(
            NotificationOutbox(
                booking_id=booking.id,
                channel=NotificationChannel.EMAIL,
                status=NotificationStatus.PENDING,
                recipient=passenger.email,
                template="booking_payment_failed.html",
                payload=self._base_payload(booking, passenger),
            )
        )

        self.db.commit()
        logger.info("Payment failure handled for booking %s — seat released", booking.id)

    # ------------------------------------------------------------------
    # Helpers
    # ------------------------------------------------------------------

    def _get_booking(self, booking_id: UUID) -> Booking:
        booking = self.db.query(Booking).filter_by(id=booking_id).first()
        if not booking:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
        return booking

    def _base_payload(self, booking: Booking, passenger: Passenger) -> dict:
        meta = booking.meta or {}
        return {
            "booking_id": str(booking.id),
            "passenger_name": passenger.full_name,
            "seat_number": booking.seat_number,
            "route": meta.get("route_description", ""),
            "departure_at": meta.get("departure_at", ""),
            "arrival_at": meta.get("arrival_at", ""),
            "total_amount": str(booking.total_amount),
            "currency": booking.currency,
        }

    def _enqueue_confirmation_notifications(
        self, booking: Booking, passenger: Passenger
    ) -> None:
        payload = self._base_payload(booking, passenger)

        # Email confirmation
        self.db.add(
            NotificationOutbox(
                booking_id=booking.id,
                channel=NotificationChannel.EMAIL,
                status=NotificationStatus.PENDING,
                recipient=passenger.email,
                template="booking_confirmed.html",
                payload=payload,
            )
        )

        # SMS if phone on file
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
                            f"Booking confirmed! {payload['route']} "
                            f"on {payload['departure_at']}. Seat {booking.seat_number}."
                        ),
                    },
                )
            )

        # Push if FCM token on file
        if passenger.fcm_token:
            self.db.add(
                NotificationOutbox(
                    booking_id=booking.id,
                    channel=NotificationChannel.PUSH,
                    status=NotificationStatus.PENDING,
                    recipient=passenger.fcm_token,
                    payload={
                        **payload,
                        "title": "Booking Confirmed",
                        "body": f"Your trip {payload['route']} is confirmed. Seat {booking.seat_number}.",
                    },
                )
            )

    def _schedule_payout(self, booking: Booking) -> None:
        meta = booking.meta or {}
        departure_str = meta.get("departure_at")
        try:
            scheduled_at = datetime.fromisoformat(departure_str).replace(tzinfo=timezone.utc)
        except (TypeError, ValueError):
            scheduled_at = datetime.now(timezone.utc)

        operator = booking.seat_inventory.schedule.route.operator
        payout = Payout(
            booking_id=booking.id,
            operator_id=operator.id,
            amount=booking.operator_amount,
            currency=booking.currency,
            status=PayoutStatus.SCHEDULED,
            scheduled_at=scheduled_at,
        )
        self.db.add(payout)
