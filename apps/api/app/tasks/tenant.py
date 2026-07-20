"""Celery tenancy helper — the reference pattern for tenant-scoped background work.

Tenant-scoped tasks take `tenant_id` as an explicit first argument and open their
DB session through `tenant_session`, which arms the RLS GUC before any query.
Beat jobs enumerate active tenants and fan out one sub-task per tenant. See ADR-0002.
"""

import uuid
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.tenancy import arm_tenant


@asynccontextmanager
async def tenant_session(
    factory: async_sessionmaker[AsyncSession], tenant_id: uuid.UUID
) -> AsyncIterator[AsyncSession]:
    """Open a DB session bound to `tenant_id` (RLS GUC armed) for a Celery task."""
    async with factory() as session:
        await arm_tenant(session, tenant_id)
        yield session
