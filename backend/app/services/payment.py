import logging
from decimal import Decimal
from uuid import UUID

import stripe
from fastapi import HTTPException, status
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.stripe_client import stripe  # noqa: F811 — initialised with api_key
from app.models.booking import Booking, BookingStatus
from app.models.payment_transaction import PaymentTransaction, TransactionStatus

logger = logging.getLogger(__name__)

# Stripe amounts are in smallest currency unit (cents)
_CENTS = 100


def _to_cents(amount: Decimal) -> int:
    return int(amount * _CENTS)


class PaymentService:
    def __init__(self, db: Session):
        self.db = db

    # ------------------------------------------------------------------
    # Create Stripe Checkout Session
    # ------------------------------------------------------------------

    def create_checkout_session(
        self,
        booking: Booking,
        operator_stripe_account_id: str,
        passenger_email: str,
    ) -> str:
        """
        Creates a Stripe Checkout session in 'payment' mode.
        Uses Stripe Connect so the operator receives the fare minus the platform fee.
        Returns the hosted checkout URL.
        """
        if booking.status not in (BookingStatus.DRAFT, BookingStatus.SEAT_LOCKED):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Cannot create payment for booking in status {booking.status}",
            )

        total_cents = _to_cents(booking.total_amount)
        fee_cents = _to_cents(booking.platform_fee)

        try:
            session = stripe.checkout.Session.create(
                mode="payment",
                customer_email=passenger_email,
                line_items=[
                    {
                        "price_data": {
                            "currency": booking.currency.lower(),
                            "unit_amount": total_cents,
                            "product_data": {
                                "name": f"Transport Booking #{str(booking.id)[:8].upper()}",
                                "description": booking.meta.get("route_description", "")
                                if booking.meta
                                else "",
                            },
                        },
                        "quantity": 1,
                    }
                ],
                payment_intent_data={
                    # Platform retains the fee; operator receives the remainder
                    "application_fee_amount": fee_cents,
                    "transfer_data": {
                        "destination": operator_stripe_account_id,
                    },
                },
                success_url=f"{settings.PAYMENT_SUCCESS_URL}?session_id={{CHECKOUT_SESSION_ID}}",
                cancel_url=settings.PAYMENT_CANCEL_URL,
                metadata={
                    "booking_id": str(booking.id),
                    "seat_number": booking.seat_number,
                },
            )
        except stripe.StripeError as exc:
            logger.exception("Stripe session creation failed for booking %s", booking.id)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Payment provider error: {exc.user_message}",
            ) from exc

        # Store session ID on booking
        booking.stripe_session_id = session.id
        booking.status = BookingStatus.PAYMENT_PENDING
        self.db.commit()

        logger.info("Stripe checkout session created: %s for booking %s", session.id, booking.id)
        return session.url

    # ------------------------------------------------------------------
    # Webhook verification and dispatch
    # ------------------------------------------------------------------

    def construct_webhook_event(self, payload: bytes, sig_header: str) -> stripe.Event:
        try:
            return stripe.Webhook.construct_event(
                payload, sig_header, settings.STRIPE_WEBHOOK_SECRET
            )
        except stripe.SignatureVerificationError as exc:
            logger.warning("Invalid Stripe webhook signature: %s", exc)
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Invalid webhook signature",
            ) from exc

    def get_booking_by_session(self, session_id: str) -> Booking:
        booking = self.db.query(Booking).filter_by(stripe_session_id=session_id).first()
        if not booking:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No booking found for Stripe session {session_id}",
            )
        return booking

    def record_payment_success(
        self, booking: Booking, stripe_session: dict
    ) -> PaymentTransaction:
        """
        Persist a successful payment transaction record.
        Called from the order pipeline after webhook fires.
        """
        payment_intent = stripe_session.get("payment_intent", "")
        txn = PaymentTransaction(
            booking_id=booking.id,
            stripe_payment_intent_id=payment_intent,
            amount=booking.total_amount,
            currency=booking.currency,
            status=TransactionStatus.SUCCEEDED,
            stripe_event=stripe_session,
        )
        self.db.add(txn)
        # Booking status is advanced by the order pipeline orchestrator
        return txn

    def record_payment_failure(
        self, booking: Booking, stripe_session: dict
    ) -> PaymentTransaction:
        txn = PaymentTransaction(
            booking_id=booking.id,
            stripe_payment_intent_id=stripe_session.get("payment_intent"),
            amount=booking.total_amount or Decimal("0"),
            currency=booking.currency,
            status=TransactionStatus.FAILED,
            stripe_event=stripe_session,
        )
        self.db.add(txn)
        return txn

    # ------------------------------------------------------------------
    # Refunds
    # ------------------------------------------------------------------

    def issue_refund(
        self,
        booking: Booking,
        refund_amount: Decimal,
        reason: str = "requested_by_customer",
    ) -> dict:
        """
        Issues a Stripe refund for the given amount.
        For full refunds pass booking.total_amount; for partial pass the computed amount.
        """
        txn = booking.payment_transaction
        if not txn or txn.status not in (
            TransactionStatus.SUCCEEDED,
            TransactionStatus.PARTIALLY_REFUNDED,
        ):
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="No successful payment found to refund.",
            )

        try:
            refund = stripe.Refund.create(
                payment_intent=txn.stripe_payment_intent_id,
                amount=_to_cents(refund_amount),
                reason=reason,
            )
        except stripe.StripeError as exc:
            logger.exception("Stripe refund failed for booking %s", booking.id)
            raise HTTPException(
                status_code=status.HTTP_502_BAD_GATEWAY,
                detail=f"Refund failed: {exc.user_message}",
            ) from exc

        # Update transaction record
        txn.stripe_refund_id = refund.id
        txn.refunded_amount = (txn.refunded_amount or Decimal("0")) + refund_amount
        if txn.refunded_amount >= txn.amount:
            txn.status = TransactionStatus.REFUNDED
        else:
            txn.status = TransactionStatus.PARTIALLY_REFUNDED

        logger.info(
            "Refund issued: %s for booking %s amount=%s",
            refund.id,
            booking.id,
            refund_amount,
        )
        return refund
