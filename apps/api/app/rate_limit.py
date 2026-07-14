from fastapi import Request
from slowapi import Limiter
from slowapi.util import get_remote_address

from app.config import get_settings


def _key_func(request: Request) -> str:
    settings = get_settings()
    if settings.trust_proxy:
        # First hop of X-Forwarded-For — Render/ALB append the real client first
        forwarded = request.headers.get("X-Forwarded-For", "")
        if forwarded:
            return forwarded.split(",")[0].strip()
    return get_remote_address(request)


def create_limiter() -> Limiter:
    settings = get_settings()
    return Limiter(
        key_func=_key_func,
        storage_uri=settings.redis_url,
        default_limits=[settings.global_rate_limit],
        enabled=settings.rate_limit_enabled,
    )


limiter = create_limiter()
