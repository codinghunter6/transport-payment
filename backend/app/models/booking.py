import uuid
from decimal import Decimal
from enum import Enum
from sqlalchemy import String, Numeric, ForeignKey, Enum as SAEnum
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID, JSONB
from app.core.database import Base
from app.models.base import UUIDMixin, TimestampMixin


class BookingStatus(str, Enum):
    DRAFT = "DRAFT"
    SEAT_LOCKED = "SEAT_LOCKED"
    PAYMENT_PENDING = "PAYMENT_PENDING"
    PAYMENT_FAILED = "PAYMENT_FAILED"
    CONFIRMED = "CONFIRMED"
    COMPLETED = "COMPLETED"
    CANCELLED = "CANCELLED"
    REFUNDED = "REFUNDED"


class Booking(UUIDMixin, TimestampMixin, Base):
    """
    Central order record. Progresses through BookingStatus via the order pipeline.
    Stripe session + payment amounts are denormalised here for quick access.
    """

    __tablename__ = "booking"

    passenger_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("passenger.id"), nullable=False
    )
    seat_inventory_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("seat_inventory.id"), nullable=False
    )
    seat_number: Mapped[str] = mapped_column(String(10), nullable=False)
    status: Mapped[BookingStatus] = mapped_column(
        SAEnum(BookingStatus), default=BookingStatus.DRAFT, nullable=False
    )

    # Payment fields — populated once Stripe session is created
    stripe_session_id: Mapped[str | None] = mapped_column(String(200), unique=True)
    total_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    platform_fee: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    operator_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    tax_amount: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    currency: Mapped[str] = mapped_column(String(3), default="USD")

    # Metadata (passenger details snapshot, promo codes, etc.)
    meta: Mapped[dict | None] = mapped_column(JSONB)

    seat_inventory: Mapped["SeatInventory"] = relationship(  # noqa: F821
        "SeatInventory", back_populates="bookings"
    )
    passenger: Mapped["Passenger"] = relationship(  # noqa: F821
        "Passenger", back_populates="bookings"
    )
    payment_transaction: Mapped["PaymentTransaction | None"] = relationship(  # noqa: F821
        "PaymentTransaction", back_populates="booking", uselist=False
    )
    payout: Mapped["Payout | None"] = relationship(  # noqa: F821
        "Payout", back_populates="booking", uselist=False
    )


class Passenger(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "passenger"

    email: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    full_name: Mapped[str] = mapped_column(String(200), nullable=False)
    phone: Mapped[str | None] = mapped_column(String(50))
    fcm_token: Mapped[str | None] = mapped_column(String(500))
    hashed_password: Mapped[str] = mapped_column(String(200), nullable=False)

    bookings: Mapped[list["Booking"]] = relationship("Booking", back_populates="passenger")
