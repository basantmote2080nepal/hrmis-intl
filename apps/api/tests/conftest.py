"""Test harness: real Postgres + Redis + MinIO (run `task dev` first).

Two DB roles, per ADR-0002:
- OWNER (`app`, from DATABASE_MIGRATE_URL) runs DDL/create_all, role+grant setup,
  and the between-test TRUNCATE.
- RUNTIME (`app_rt`, from DATABASE_URL) is what the app connects as — a
  non-superuser role, so Postgres RLS actually applies. The behavioural RLS tests
  run through it, so a leak fails CI instead of production.

Tables are built with `Base.metadata.create_all` (RLS attached via after_create
DDL events), truncated between tests. Rate limiting disabled globally.
"""

import os
import uuid
from collections.abc import AsyncIterator
from urllib.parse import urlparse

# Environment MUST be set before any app import (settings are cached).
_RUNTIME_DB = os.environ.get("DATABASE_URL", "postgresql+asyncpg://app_rt:app_rt@localhost:5432/app")
os.environ["DATABASE_URL"] = _RUNTIME_DB.rsplit("/", 1)[0] + "/app_test"
_OWNER_DB = os.environ.get("DATABASE_MIGRATE_URL", "postgresql+asyncpg://app:app@localhost:5432/app")
os.environ["DATABASE_MIGRATE_URL"] = _OWNER_DB.rsplit("/", 1)[0] + "/app_test"
_DEV_REDIS = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
os.environ["REDIS_URL"] = _DEV_REDIS.rsplit("/", 1)[0] + "/1"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["ENVIRONMENT"] = "test"
# Deterministic directory auth regardless of the developer's .env
os.environ["AUTH_BACKEND"] = "stub"
os.environ["AUTH_STUB_USERS"] = "dev.user:DevPassw0rd!"
# Dedicated MinIO bucket — never touches the dev bucket
os.environ["S3_BUCKET"] = "meridian-hr-test"
# AI off in tests regardless of a developer's .env — no external LLM calls in CI
os.environ["AI_ENABLED"] = "false"

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402
from sqlalchemy.ext.asyncio import AsyncEngine, create_async_engine  # noqa: E402

from app import db as app_db  # noqa: E402
from app import redis as app_redis  # noqa: E402
from app.config import get_settings  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base  # noqa: E402
from app.tenancy import runtime_role_statements  # noqa: E402

# Owner engine (superuser) — DDL, role+grant bootstrap, and TRUNCATE. RLS never
# applies to it, so it can freely reset state between tests.
_admin_engine: AsyncEngine | None = None


def _owner_asyncpg_params(database: str) -> dict[str, object]:
    url = urlparse(os.environ["DATABASE_MIGRATE_URL"].replace("postgresql+asyncpg", "postgresql"))
    return {
        "host": url.hostname,
        "port": url.port,
        "user": url.username,
        "password": url.password,
        "database": database,
    }


async def _ensure_test_database() -> None:
    # Connect to the owner's maintenance DB to provision app_test + the runtime role.
    admin = await asyncpg.connect(**_owner_asyncpg_params("app"))  # type: ignore[arg-type]
    try:
        exists = await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", "app_test")
        if not exists:
            await admin.execute('CREATE DATABASE "app_test"')
        settings = get_settings()
        role, password = settings.db_runtime_role, settings.db_runtime_password
        role_exists = await admin.fetchval("SELECT 1 FROM pg_roles WHERE rolname = $1", role)
        if not role_exists:
            await admin.execute(f"CREATE ROLE {role} LOGIN PASSWORD '{password}'")  # noqa: S608
    finally:
        await admin.close()


async def _grant_runtime_role(engine: AsyncEngine) -> None:
    settings = get_settings()
    statements = runtime_role_statements(settings.db_runtime_role, settings.db_runtime_password)
    async with engine.begin() as conn:
        for statement in statements:
            await conn.execute(text(statement))


@pytest.fixture(scope="session", autouse=True)
async def _infra() -> AsyncIterator[None]:
    global _admin_engine
    await _ensure_test_database()
    _admin_engine = create_async_engine(os.environ["DATABASE_MIGRATE_URL"], pool_pre_ping=True)
    # Owner builds the schema (RLS installed via after_create DDL events), then
    # grants the runtime role DML on it.
    async with _admin_engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    await _grant_runtime_role(_admin_engine)

    # The app itself connects as the runtime (app_rt) role — RLS enforced.
    app_db.init_db()
    app_redis.init_redis()
    from app.storage import get_storage_backend

    await get_storage_backend().ensure_bucket()
    yield
    await app_redis.dispose_redis()
    await app_db.dispose_db()
    await _admin_engine.dispose()
    _admin_engine = None


@pytest.fixture(autouse=True)
async def _clean_state(_infra: None) -> AsyncIterator[None]:
    yield
    assert _admin_engine is not None
    async with _admin_engine.begin() as conn:
        # Owner truncate (RLS-exempt) so new tables are cleaned automatically.
        tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    await app_redis.get_redis().flushdb()


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


async def create_tenant(name: str, slug: str) -> uuid.UUID:
    """Insert a tenant via the owner engine; returns its id."""
    assert _admin_engine is not None
    tenant_id = uuid.uuid4()
    async with _admin_engine.begin() as conn:
        await conn.execute(
            text(
                "INSERT INTO tenants (id, name, slug, feature_flags, is_active,"
                " created_at, updated_at)"
                " VALUES (:id, :name, :slug, '{}', true, now(), now())"
            ),
            {"id": tenant_id, "name": name, "slug": slug},
        )
    return tenant_id


async def attach_tenant(email: str, tenant_id: uuid.UUID) -> None:
    """Bind a registered user to a tenant (owner engine; users is not RLS-scoped)."""
    assert _admin_engine is not None
    async with _admin_engine.begin() as conn:
        await conn.execute(
            text("UPDATE users SET tenant_id = :tid WHERE email = :email"),
            {"tid": tenant_id, "email": email.lower()},
        )


@pytest.fixture
async def demo_tenant() -> uuid.UUID:
    return await create_tenant("Demo Tenant", "demo-tenant")


@pytest.fixture
async def registered_user(client: AsyncClient, demo_tenant: uuid.UUID) -> dict[str, str]:
    creds = {"email": "user@example.com", "password": "correct-horse-9"}
    resp = await client.post("/api/v1/auth/register", json=creds)
    assert resp.status_code == 201, resp.text
    # Bind to a tenant so tenant-scoped routes work (login re-reads user.tenant_id).
    await attach_tenant(creds["email"], demo_tenant)
    return creds


async def login_mobile(client: AsyncClient, creds: dict[str, str]) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={**creds, "client": "mobile"})
    assert resp.status_code == 200, resp.text
    body: dict[str, str] = resp.json()
    return body
