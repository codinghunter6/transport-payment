import uuid
from decimal import Decimal
from enum import Enum
from sqlalchemy import String, Numeric, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.core.database import Base
from app.models.base import UUIDMixin, TimestampMixin


class TransactionStatus(str, Enum):
    PENDING = "PENDING"
    SUCCEEDED = "SUCCEEDED"
    FAILED = "FAILED"
    REFUNDED = "REFUNDED"
    PARTIALLY_REFUNDED = "PARTIALLY_REFUNDED"


class PaymentTransaction(UUIDMixin, TimestampMixin, Base):
    """
    Immutable record of every Stripe payment event linked to a booking.
    One booking has one primary transaction; refunds create additional records.
    """

    __tablename__ = "payment_transaction"

    booking_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("booking.id"), nullable=False
    )
    stripe_payment_intent_id: Mapped[str | None] = mapped_column(String(200))
    stripe_charge_id: Mapped[str | None] = mapped_column(String(200))
    stripe_refund_id: Mapped[str | None] = mapped_column(String(200))
    amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    refunded_amount: Mapped[Decimal] = mapped_column(Numeric(10, 2), default=0)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    status: Mapped[TransactionStatus] = mapped_column(
        SAEnum(TransactionStatus), default=TransactionStatus.PENDING, nullable=False
    )
    # Raw Stripe event payload for audit trail
    stripe_event: Mapped[dict | None] = mapped_column(JSONB)

    booking: Mapped["Booking"] = relationship("Booking", back_populates="payment_transaction")  # noqa: F821
