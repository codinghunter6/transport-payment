from uuid import UUID

from fastapi import APIRouter, Depends, status
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.redis import get_redis
from app.services.cancellation import CancellationService
from app.services.order_pipeline import OrderPipeline

router = APIRouter(prefix="/bookings", tags=["bookings"])


class CreateBookingRequest(BaseModel):
    passenger_id: UUID
    schedule_id: UUID
    seat_number: str


class BookingResponse(BaseModel):
    id: UUID
    status: str
    seat_number: str
    total_amount: str | None
    platform_fee: str | None
    operator_amount: str | None
    tax_amount: str | None
    currency: str
    route_description: str | None

    class Config:
        from_attributes = True


@router.post("/", response_model=BookingResponse, status_code=status.HTTP_201_CREATED)
async def create_booking(
    body: CreateBookingRequest,
    db: Session = Depends(get_db),
    redis=Depends(get_redis),
):
    """Creates a draft booking and returns it. No seat is locked yet."""
    pipeline = OrderPipeline(db, redis)
    booking = pipeline.create_draft(
        passenger_id=body.passenger_id,
        schedule_id=body.schedule_id,
        seat_number=body.seat_number,
    )
    return _serialize(booking)


@router.post("/{booking_id}/lock", response_model=BookingResponse)
async def lock_seat(
    booking_id: UUID,
    db: Session = Depends(get_db),
    redis=Depends(get_redis),
):
    """Phase 1: Locks the seat for 10 minutes while the passenger checks out."""
    pipeline = OrderPipeline(db, redis)
    booking = await pipeline.phase1_lock_seat(booking_id)
    return _serialize(booking)


@router.post("/{booking_id}/payment-session")
async def create_payment_session(
    booking_id: UUID,
    db: Session = Depends(get_db),
    redis=Depends(get_redis),
):
    """Phase 2: Creates a Stripe Checkout session and returns the hosted URL."""
    pipeline = OrderPipeline(db, redis)
    checkout_url = pipeline.phase2_create_payment(booking_id)
    return {"checkout_url": checkout_url}


@router.post("/{booking_id}/cancel", response_model=BookingResponse)
async def cancel_booking(
    booking_id: UUID,
    db: Session = Depends(get_db),
    redis=Depends(get_redis),
):
    """Cancels a booking with time-based refund policy enforcement."""
    service = CancellationService(db, redis)
    booking = await service.cancel_booking(booking_id)
    return _serialize(booking)


@router.get("/{booking_id}", response_model=BookingResponse)
def get_booking(booking_id: UUID, db: Session = Depends(get_db)):
    from app.models.booking import Booking
    from fastapi import HTTPException

    booking = db.query(Booking).filter_by(id=booking_id).first()
    if not booking:
        raise HTTPException(status_code=404, detail="Booking not found")
    return _serialize(booking)


def _serialize(booking) -> dict:
    meta = booking.meta or {}
    return {
        "id": booking.id,
        "status": booking.status.value,
        "seat_number": booking.seat_number,
        "total_amount": str(booking.total_amount) if booking.total_amount else None,
        "platform_fee": str(booking.platform_fee) if booking.platform_fee else None,
        "operator_amount": str(booking.operator_amount) if booking.operator_amount else None,
        "tax_amount": str(booking.tax_amount) if booking.tax_amount else None,
        "currency": booking.currency,
        "route_description": meta.get("route_description"),
    }
