"""
Notification Dispatcher
=======================
Dispatches outbox records via the appropriate channel (Email/SMS/Push).
Called by the Celery outbox worker — never called inline during a request.
"""

import logging
from pathlib import Path

import boto3
from botocore.exceptions import BotoCoreError, ClientError
from jinja2 import Environment, FileSystemLoader, select_autoescape

from app.core.config import settings
from app.models.notification import NotificationChannel, NotificationOutbox

logger = logging.getLogger(__name__)

_TEMPLATE_DIR = Path(__file__).parent.parent / "templates" / "email"


def _get_jinja_env() -> Environment:
    return Environment(
        loader=FileSystemLoader(str(_TEMPLATE_DIR)),
        autoescape=select_autoescape(["html"]),
    )


# ------------------------------------------------------------------
# Email via AWS SES
# ------------------------------------------------------------------

def send_email(notification: NotificationOutbox) -> None:
    template_name = notification.template or "generic.html"
    payload = notification.payload or {}

    try:
        env = _get_jinja_env()
        template = env.get_template(template_name)
        html_body = template.render(**payload)
    except Exception as exc:
        raise RuntimeError(f"Template render failed for {template_name}: {exc}") from exc

    subject = payload.get("subject", "Your Transport Platform Booking")

    ses = boto3.client(
        "ses",
        region_name=settings.AWS_REGION,
        aws_access_key_id=settings.AWS_ACCESS_KEY_ID,
        aws_secret_access_key=settings.AWS_SECRET_ACCESS_KEY,
    )
    try:
        ses.send_email(
            Source=f"{settings.MAIL_FROM_NAME} <{settings.MAIL_FROM}>",
            Destination={"ToAddresses": [notification.recipient]},
            Message={
                "Subject": {"Data": subject, "Charset": "UTF-8"},
                "Body": {"Html": {"Data": html_body, "Charset": "UTF-8"}},
            },
        )
        logger.info("Email sent to %s (booking %s)", notification.recipient, notification.booking_id)
    except (BotoCoreError, ClientError) as exc:
        raise RuntimeError(f"SES send failed: {exc}") from exc


# ------------------------------------------------------------------
# SMS via Twilio
# ------------------------------------------------------------------

def send_sms(notification: NotificationOutbox) -> None:
    from twilio.rest import Client
    from twilio.base.exceptions import TwilioRestException

    message_body = notification.payload.get("message", "Your booking has been updated.")

    client = Client(settings.TWILIO_ACCOUNT_SID, settings.TWILIO_AUTH_TOKEN)
    try:
        client.messages.create(
            body=message_body,
            from_=settings.TWILIO_FROM_NUMBER,
            to=notification.recipient,
        )
        logger.info("SMS sent to %s (booking %s)", notification.recipient, notification.booking_id)
    except TwilioRestException as exc:
        raise RuntimeError(f"Twilio SMS failed: {exc}") from exc


# ------------------------------------------------------------------
# Push via Firebase FCM
# ------------------------------------------------------------------

def send_push(notification: NotificationOutbox) -> None:
    import firebase_admin
    from firebase_admin import credentials, messaging

    if not firebase_admin._apps:
        cred = credentials.Certificate(settings.FIREBASE_CREDENTIALS_PATH)
        firebase_admin.initialize_app(cred)

    payload = notification.payload
    message = messaging.Message(
        notification=messaging.Notification(
            title=payload.get("title", "Transport Platform"),
            body=payload.get("body", ""),
        ),
        token=notification.recipient,
        data={k: str(v) for k, v in payload.items() if k not in ("title", "body")},
    )
    try:
        messaging.send(message)
        logger.info("Push sent to token %s… (booking %s)", notification.recipient[:10], notification.booking_id)
    except Exception as exc:
        raise RuntimeError(f"FCM push failed: {exc}") from exc


# ------------------------------------------------------------------
# Dispatcher
# ------------------------------------------------------------------

CHANNEL_DISPATCH = {
    NotificationChannel.EMAIL: send_email,
    NotificationChannel.SMS: send_sms,
    NotificationChannel.PUSH: send_push,
}


def dispatch(notification: NotificationOutbox) -> None:
    handler = CHANNEL_DISPATCH.get(notification.channel)
    if not handler:
        raise ValueError(f"No dispatcher for channel {notification.channel}")
    handler(notification)
