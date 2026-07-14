"""Email backends. Dev default: console (prints to logs).

Real providers (Resend/SES/…) are an add-on — see .claude/skills/addons/addon-email-provider.
Implement EmailBackend and register it in get_email_backend().
"""

from typing import Protocol

from app.config import get_settings
from app.logging import get_logger

logger = get_logger(__name__)


class EmailBackend(Protocol):
    def send(self, to: str, subject: str, body: str) -> None: ...


class ConsoleEmailBackend:
    def send(self, to: str, subject: str, body: str) -> None:
        logger.info("email_sent_console", to=to, subject=subject, body=body)


def get_email_backend() -> EmailBackend:
    backend = get_settings().email_backend
    if backend == "console":
        return ConsoleEmailBackend()
    raise ValueError(f"Unknown EMAIL_BACKEND={backend!r} — see addon-email-provider skill")
