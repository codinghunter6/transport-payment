from celery import Celery
from app.core.config import settings

celery_app = Celery(
    "transport_platform",
    broker=settings.REDIS_URL,
    backend=settings.REDIS_URL,
    include=[
        "app.tasks.notification",
        "app.tasks.payout",
        "app.tasks.lock_expiry",
    ],
)

celery_app.conf.update(
    task_serializer="json",
    accept_content=["json"],
    result_serializer="json",
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        "process-notification-outbox": {
            "task": "app.tasks.notification.process_notification_outbox",
            "schedule": 30.0,  # every 30 seconds
        },
        "process-due-payouts": {
            "task": "app.tasks.payout.process_due_payouts",
            "schedule": 300.0,  # every 5 minutes
        },
    },
)
