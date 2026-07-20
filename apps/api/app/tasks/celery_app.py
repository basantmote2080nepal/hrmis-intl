from celery import Celery

from app.config import get_settings

settings = get_settings()

celery_app = Celery(
    "api",
    broker=settings.redis_url,
    backend=settings.redis_url,
    include=["app.tasks.email", "app.tasks.rag_index", "app.tasks.expiry"],
)

celery_app.conf.update(
    task_serializer="json",
    result_serializer="json",
    accept_content=["json"],
    timezone="UTC",
    enable_utc=True,
    beat_schedule={
        # Batched AI corpus sync: recomputes work from SQL each tick, so missed
        # ticks or Redis restarts self-heal. No-ops when ai_enabled=false.
        "rag-index-sync": {
            "task": "rag_index_sync",
            "schedule": settings.ai_index_interval_minutes * 60,
        },
        # Daily document-expiry scan: fans out one idempotent sub-task per tenant.
        "scan-expiries": {
            "task": "scan_expiries",
            "schedule": settings.expiry_scan_interval_minutes * 60,
        },
    },
)
