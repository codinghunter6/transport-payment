import logging
from uuid import UUID
from sqlalchemy.orm import Session
from sqlalchemy import select
from fastapi import HTTPException, status

from app.core.redis import acquire_seat_lock, release_seat_lock, get_seat_lock_owner
from app.models.seat_inventory import SeatInventory
from app.models.booking import Booking, BookingStatus

logger = logging.getLogger(__name__)


class InventoryService:
    def __init__(self, db: Session, redis):
        self.db = db
        self.redis = redis

    # ------------------------------------------------------------------
    # Availability
    # ------------------------------------------------------------------

    def get_seat_inventory(self, schedule_id: UUID) -> SeatInventory:
        inv = self.db.query(SeatInventory).filter_by(schedule_id=schedule_id).first()
        if not inv:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail=f"No seat inventory found for schedule {schedule_id}",
            )
        return inv

    def is_available(self, schedule_id: UUID) -> bool:
        inv = self.get_seat_inventory(schedule_id)
        return inv.available_seats > 0

    # ------------------------------------------------------------------
    # Locking — Phase 1 of the order pipeline
    # ------------------------------------------------------------------

    async def lock_seat(
        self, seat_inventory_id: UUID, seat_number: str, booking_id: str
    ) -> bool:
        """
        Two-phase lock:
          1. Redis NX lock — prevents concurrent requests from both proceeding
          2. PostgreSQL SELECT FOR UPDATE decrement — durable decrement in DB

        Returns True on success, raises HTTPException on conflict or no availability.
        """
        # Step 1: Try Redis lock (fast, prevents race)
        acquired = await acquire_seat_lock(
            self.redis,
            str(seat_inventory_id),
            seat_number,
            booking_id,
        )
        if not acquired:
            owner = await get_seat_lock_owner(self.redis, str(seat_inventory_id), seat_number)
            if owner == booking_id:
                # Idempotent — this booking already holds the lock
                return True
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail=f"Seat {seat_number} is currently held by another passenger. Please choose a different seat.",
            )

        # Step 2: Decrement available_seats atomically in PostgreSQL
        try:
            inv = (
                self.db.execute(
                    select(SeatInventory)
                    .where(SeatInventory.id == seat_inventory_id)
                    .with_for_update()
                )
                .scalars()
                .first()
            )
            if not inv:
                await release_seat_lock(self.redis, str(seat_inventory_id), seat_number)
                raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Seat inventory not found")

            if inv.available_seats <= 0:
                await release_seat_lock(self.redis, str(seat_inventory_id), seat_number)
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="No seats available on this schedule.",
                )

            inv.available_seats -= 1
            self.db.commit()
            logger.info(
                "Seat locked: inventory=%s seat=%s booking=%s remaining=%d",
                seat_inventory_id,
                seat_number,
                booking_id,
                inv.available_seats,
            )
            return True

        except HTTPException:
            raise
        except Exception as exc:
            # If DB write fails, release the Redis lock so it doesn't stay stuck
            await release_seat_lock(self.redis, str(seat_inventory_id), seat_number)
            self.db.rollback()
            logger.exception("Failed to decrement seat inventory for booking %s", booking_id)
            raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail="Failed to reserve seat. Please try again.",
            ) from exc

    # ------------------------------------------------------------------
    # Release — called on lock expiry, payment failure, or cancellation
    # ------------------------------------------------------------------

    async def release_seat(
        self, seat_inventory_id: UUID, seat_number: str, booking_id: str
    ) -> None:
        """
        Reverse the lock: re-increment available_seats and delete the Redis key.
        Safe to call even if the lock no longer exists (idempotent).
        """
        # Re-increment in PostgreSQL
        try:
            inv = (
                self.db.execute(
                    select(SeatInventory)
                    .where(SeatInventory.id == seat_inventory_id)
                    .with_for_update()
                )
                .scalars()
                .first()
            )
            if inv:
                inv.available_seats = min(inv.available_seats + 1, inv.total_seats)
                self.db.commit()
        except Exception:
            self.db.rollback()
            logger.exception("Failed to release seat inventory for booking %s", booking_id)

        # Clear Redis lock
        await release_seat_lock(self.redis, str(seat_inventory_id), seat_number)
        logger.info(
            "Seat released: inventory=%s seat=%s booking=%s",
            seat_inventory_id,
            seat_number,
            booking_id,
        )

    # ------------------------------------------------------------------
    # Promote lock — called after payment succeeds (lock becomes permanent)
    # ------------------------------------------------------------------

    async def promote_lock_to_confirmed(
        self, seat_inventory_id: UUID, seat_number: str, booking_id: str
    ) -> None:
        """
        After payment is confirmed the Redis TTL-based lock is no longer needed
        because the booking DB record is the authoritative source of truth.
        We simply remove the Redis key to free memory.
        """
        await release_seat_lock(self.redis, str(seat_inventory_id), seat_number)
        logger.info(
            "Lock promoted to confirmed booking: inventory=%s seat=%s booking=%s",
            seat_inventory_id,
            seat_number,
            booking_id,
        )
