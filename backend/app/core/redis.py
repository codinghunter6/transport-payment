import redis.asyncio as aioredis
from redis.asyncio import Redis
from app.core.config import settings

_redis_client: Redis | None = None


async def get_redis() -> Redis:
    global _redis_client
    if _redis_client is None:
        _redis_client = aioredis.from_url(
            settings.REDIS_URL,
            encoding="utf-8",
            decode_responses=True,
        )
    return _redis_client


def seat_lock_key(seat_inventory_id: str, seat_number: str) -> str:
    return f"seat_lock:{seat_inventory_id}:{seat_number}"


def booking_lock_key(booking_id: str) -> str:
    return f"booking_lock:{booking_id}"


async def acquire_seat_lock(
    redis: Redis,
    seat_inventory_id: str,
    seat_number: str,
    booking_draft_id: str,
    ttl: int = None,
) -> bool:
    """
    Atomically set a seat lock using SET NX EX.
    Returns True if the lock was acquired, False if already locked.
    """
    from app.core.config import settings as cfg

    ttl = ttl or cfg.SEAT_LOCK_TTL_SECONDS
    key = seat_lock_key(seat_inventory_id, seat_number)
    result = await redis.set(key, booking_draft_id, nx=True, ex=ttl)
    return result is not None


async def release_seat_lock(
    redis: Redis, seat_inventory_id: str, seat_number: str
) -> bool:
    key = seat_lock_key(seat_inventory_id, seat_number)
    deleted = await redis.delete(key)
    return deleted > 0


async def get_seat_lock_owner(
    redis: Redis, seat_inventory_id: str, seat_number: str
) -> str | None:
    key = seat_lock_key(seat_inventory_id, seat_number)
    return await redis.get(key)


async def extend_seat_lock(
    redis: Redis,
    seat_inventory_id: str,
    seat_number: str,
    booking_draft_id: str,
    ttl: int = None,
) -> bool:
    """Extend TTL only if this booking still owns the lock."""
    from app.core.config import settings as cfg

    ttl = ttl or cfg.SEAT_LOCK_TTL_SECONDS
    key = seat_lock_key(seat_inventory_id, seat_number)
    owner = await redis.get(key)
    if owner == booking_draft_id:
        await redis.expire(key, ttl)
        return True
    return False
