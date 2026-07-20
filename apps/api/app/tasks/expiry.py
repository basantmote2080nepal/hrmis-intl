"""Document-expiry beat task.

Orchestration only (coverage-exempt like all app/tasks/*); the testable logic is
`app/services/expiry.py`. `scan_expiries` (beat) fans out one `scan_tenant_expiries`
per active tenant; each runs the scanner on a tenant-armed session so RLS scopes
it and the dispatch ledger keeps it idempotent. See ADR-0002 §Celery.
"""

import asyncio
import uuid
from datetime import UTC, datetime

from sqlalchemy import select

from app.config import get_settings
from app.logging import get_logger
from app.models.tenant import Tenant
from app.services.expiry import ExpiryScanner
from app.tasks.celery_app import celery_app
from app.tasks.tenant import tenant_session

logger = get_logger(__name__)


async def _active_tenant_ids() -> list[uuid.UUID]:
    from app.db import create_engine, create_session_factory

    engine = create_engine()
    factory = create_session_factory(engine)
    try:
        async with factory() as session:
            stmt = select(Tenant.id).where(Tenant.is_active.is_(True), Tenant.deleted_at.is_(None))
            return list((await session.execute(stmt)).scalars().all())
    finally:
        await engine.dispose()


async def _scan_tenant(tenant_id: uuid.UUID) -> int:
    from app.db import create_engine, create_session_factory

    settings = get_settings()
    engine = create_engine()
    factory = create_session_factory(engine)
    try:
        async with tenant_session(factory, tenant_id) as session:
            scanner = ExpiryScanner(session, settings.expiry_reminder_ladder)
            return await scanner.scan(datetime.now(UTC).date())
    finally:
        await engine.dispose()


@celery_app.task(name="scan_expiries")
def scan_expiries() -> None:
    """Beat entry: fan out one scan sub-task per active tenant."""
    tenant_ids = asyncio.run(_active_tenant_ids())
    for tenant_id in tenant_ids:
        scan_tenant_expiries.delay(str(tenant_id))
    logger.info("expiry_scan_fanned_out", tenants=len(tenant_ids))


@celery_app.task(name="scan_tenant_expiries")
def scan_tenant_expiries(tenant_id: str) -> None:
    created = asyncio.run(_scan_tenant(uuid.UUID(tenant_id)))
    logger.info("expiry_scan_finished", tenant_id=tenant_id, notifications=created)
