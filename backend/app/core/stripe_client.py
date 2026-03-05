import stripe
from app.core.config import settings

stripe.api_key = settings.STRIPE_SECRET_KEY

# Re-export for convenience
__all__ = ["stripe"]
