"""Demo Celery task — proves worker wiring end-to-end (enqueued by forgot-password)."""

from app.config import get_settings
from app.emails.backend import get_email_backend
from app.tasks.celery_app import celery_app


@celery_app.task(name="send_password_reset_email")
def send_password_reset_email(email: str, token: str) -> None:
    settings = get_settings()
    reset_link = f"{settings.web_base_url}/reset-password?token={token}"
    get_email_backend().send(
        to=email,
        subject="Reset your password",
        body=f"Use this link within 1 hour: {reset_link}",
    )
