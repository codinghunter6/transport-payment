import uuid
from sqlalchemy import String, Integer, ForeignKey, UniqueConstraint
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base
from app.models.base import UUIDMixin, TimestampMixin


class SeatInventory(UUIDMixin, TimestampMixin, Base):
    """
    Tracks available vs. total seat count for a specific schedule.
    available_seats is decremented atomically with SELECT FOR UPDATE when a seat is locked.
    """

    __tablename__ = "seat_inventory"

    schedule_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("schedule.id"), nullable=False
    )
    total_seats: Mapped[int] = mapped_column(Integer, nullable=False)
    available_seats: Mapped[int] = mapped_column(Integer, nullable=False)

    __table_args__ = (UniqueConstraint("schedule_id", name="uq_seat_inventory_schedule"),)

    schedule: Mapped["Schedule"] = relationship(  # noqa: F821
        "Schedule", back_populates="seat_inventory"
    )
    bookings: Mapped[list["Booking"]] = relationship(  # noqa: F821
        "Booking", back_populates="seat_inventory"
    )
