from pydantic_settings import BaseSettings
from functools import lru_cache


class Settings(BaseSettings):
    # App
    APP_NAME: str = "Transport Platform"
    DEBUG: bool = False
    SECRET_KEY: str = "change-me-in-production"

    # Database
    DATABASE_URL: str = "postgresql://transport:transport@localhost:5432/transport_db"
    DATABASE_ASYNC_URL: str = "postgresql+asyncpg://transport:transport@localhost:5432/transport_db"

    # Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    SEAT_LOCK_TTL_SECONDS: int = 600  # 10 minutes

    # Stripe
    STRIPE_SECRET_KEY: str = ""
    STRIPE_PUBLISHABLE_KEY: str = ""
    STRIPE_WEBHOOK_SECRET: str = ""
    PLATFORM_FEE_PERCENT: float = 0.10  # 10%

    # AWS SES
    AWS_REGION: str = "us-east-1"
    AWS_ACCESS_KEY_ID: str = ""
    AWS_SECRET_ACCESS_KEY: str = ""
    MAIL_FROM: str = "no-reply@transport-platform.com"
    MAIL_FROM_NAME: str = "Transport Platform"

    # Twilio
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""

    # Firebase FCM
    FIREBASE_CREDENTIALS_PATH: str = ""

    # Frontend
    FRONTEND_URL: str = "http://localhost:5173"
    PAYMENT_SUCCESS_URL: str = "http://localhost:5173/booking/confirmation"
    PAYMENT_CANCEL_URL: str = "http://localhost:5173/booking/cancelled"

    class Config:
        env_file = ".env"
        case_sensitive = True


@lru_cache()
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
