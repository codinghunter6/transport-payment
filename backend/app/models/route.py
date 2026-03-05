import uuid
from decimal import Decimal
from sqlalchemy import String, Numeric, ForeignKey, Integer, Boolean
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.dialects.postgresql import UUID
from app.core.database import Base
from app.models.base import UUIDMixin, TimestampMixin


class Operator(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "operator"

    name: Mapped[str] = mapped_column(String(200), nullable=False)
    email: Mapped[str] = mapped_column(String(200), nullable=False, unique=True)
    phone: Mapped[str | None] = mapped_column(String(50))
    stripe_account_id: Mapped[str | None] = mapped_column(String(100))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    vehicles: Mapped[list["Vehicle"]] = relationship("Vehicle", back_populates="operator")
    routes: Mapped[list["Route"]] = relationship("Route", back_populates="operator")


class Route(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "route"

    operator_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("operator.id"), nullable=False
    )
    origin: Mapped[str] = mapped_column(String(200), nullable=False)
    destination: Mapped[str] = mapped_column(String(200), nullable=False)
    distance_km: Mapped[Decimal | None] = mapped_column(Numeric(10, 2))
    base_price: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    currency: Mapped[str] = mapped_column(String(3), default="USD")
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    operator: Mapped["Operator"] = relationship("Operator", back_populates="routes")
    schedules: Mapped[list["Schedule"]] = relationship("Schedule", back_populates="route")


class Vehicle(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "vehicle"

    operator_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("operator.id"), nullable=False
    )
    name: Mapped[str] = mapped_column(String(100), nullable=False)
    type: Mapped[str] = mapped_column(String(50), nullable=False)  # bus, van, car, minibus
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    license_plate: Mapped[str | None] = mapped_column(String(50))
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    operator: Mapped["Operator"] = relationship("Operator", back_populates="vehicles")
    schedules: Mapped[list["Schedule"]] = relationship("Schedule", back_populates="vehicle")


class Schedule(UUIDMixin, TimestampMixin, Base):
    __tablename__ = "schedule"

    route_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("route.id"), nullable=False
    )
    vehicle_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("vehicle.id"), nullable=False
    )
    departure_at: Mapped[str] = mapped_column(String(50), nullable=False)  # stored as ISO string
    arrival_at: Mapped[str] = mapped_column(String(50), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True)

    route: Mapped["Route"] = relationship("Route", back_populates="schedules")
    vehicle: Mapped["Vehicle"] = relationship("Vehicle", back_populates="schedules")
    seat_inventory: Mapped[list["SeatInventory"]] = relationship(
        "SeatInventory", back_populates="schedule"
    )
