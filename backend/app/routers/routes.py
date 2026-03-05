from datetime import date

from fastapi import APIRouter, Depends, Query
from pydantic import BaseModel
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.models.route import Route, Schedule
from app.models.seat_inventory import SeatInventory

router = APIRouter(prefix="/routes", tags=["routes"])


class RouteSearchResult(BaseModel):
    schedule_id: str
    route_id: str
    origin: str
    destination: str
    departure_at: str
    arrival_at: str
    vehicle_type: str
    available_seats: int
    total_seats: int
    base_price: str
    currency: str


@router.get("/search", response_model=list[RouteSearchResult])
def search_routes(
    origin: str = Query(..., description="Departure city or stop"),
    destination: str = Query(..., description="Arrival city or stop"),
    departure_date: date = Query(..., description="Travel date (YYYY-MM-DD)"),
    db: Session = Depends(get_db),
):
    """
    Searches available schedules between origin and destination on a given date.
    Returns only schedules with at least 1 available seat.
    """
    date_str = str(departure_date)
    results = (
        db.query(Schedule, SeatInventory, Route)
        .join(Route, Schedule.route_id == Route.id)
        .join(SeatInventory, SeatInventory.schedule_id == Schedule.id)
        .filter(
            Route.origin.ilike(f"%{origin}%"),
            Route.destination.ilike(f"%{destination}%"),
            Schedule.departure_at.like(f"{date_str}%"),
            Schedule.is_active.is_(True),
            Route.is_active.is_(True),
            SeatInventory.available_seats > 0,
        )
        .all()
    )

    return [
        RouteSearchResult(
            schedule_id=str(schedule.id),
            route_id=str(route.id),
            origin=route.origin,
            destination=route.destination,
            departure_at=schedule.departure_at,
            arrival_at=schedule.arrival_at,
            vehicle_type=schedule.vehicle.type,
            available_seats=inventory.available_seats,
            total_seats=inventory.total_seats,
            base_price=str(route.base_price),
            currency=route.currency,
        )
        for schedule, inventory, route in results
    ]
