import logging

from fastapi import APIRouter, Depends, Header, HTTPException, Request, status
from sqlalchemy.orm import Session

from app.core.database import get_db
from app.core.redis import get_redis
from app.services.order_pipeline import OrderPipeline
from app.services.payment import PaymentService

router = APIRouter(prefix="/payments", tags=["payments"])
logger = logging.getLogger(__name__)


@router.post("/webhook/stripe", status_code=status.HTTP_200_OK)
async def stripe_webhook(
    request: Request,
    stripe_signature: str = Header(None, alias="stripe-signature"),
    db: Session = Depends(get_db),
    redis=Depends(get_redis),
):
    """
    Stripe webhook endpoint. Must be registered in your Stripe Dashboard.
    Handles checkout.session.completed and payment_intent.payment_failed events.
    The signature is verified before any processing — prevents spoofing.
    """
    if not stripe_signature:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Missing Stripe-Signature header")

    payload = await request.body()
    payment_service = PaymentService(db)

    event = payment_service.construct_webhook_event(payload, stripe_signature)
    pipeline = OrderPipeline(db, redis)

    event_type = event["type"]
    session_data = event["data"]["object"]

    if event_type == "checkout.session.completed":
        logger.info("Stripe webhook: checkout.session.completed session=%s", session_data.get("id"))
        await pipeline.phase3_confirm(session_data)

    elif event_type in ("payment_intent.payment_failed", "checkout.session.expired"):
        logger.info("Stripe webhook: %s session=%s", event_type, session_data.get("id"))
        await pipeline.handle_payment_failure(session_data)

    else:
        logger.debug("Stripe webhook: unhandled event type %s", event_type)

    return {"status": "ok"}
