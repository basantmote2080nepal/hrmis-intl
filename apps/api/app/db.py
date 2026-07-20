from collections.abc import AsyncIterator

from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from app.config import get_settings
from app.models.base import Base
from app.tenancy import install_tenant_session_guc

__all__ = ["Base", "create_engine", "create_session_factory"]

# Re-arm the transaction-local tenant GUC on every transaction begin (ADR-0002).
install_tenant_session_guc()


def create_engine() -> AsyncEngine:
    settings = get_settings()
    return create_async_engine(settings.database_url, echo=False, pool_pre_ping=True)


def create_session_factory(engine: AsyncEngine) -> async_sessionmaker[AsyncSession]:
    return async_sessionmaker(engine, expire_on_commit=False)


# Populated by the app lifespan; tests swap these out via dependency overrides.
_engine: AsyncEngine | None = None
_session_factory: async_sessionmaker[AsyncSession] | None = None


def init_db() -> AsyncEngine:
    global _engine, _session_factory
    _engine = create_engine()
    _session_factory = create_session_factory(_engine)
    return _engine


async def dispose_db() -> None:
    global _engine, _session_factory
    if _engine is not None:
        await _engine.dispose()
    _engine = None
    _session_factory = None


async def get_session() -> AsyncIterator[AsyncSession]:
    assert _session_factory is not None, "DB not initialized — app lifespan did not run"
    async with _session_factory() as session:
        yield session
