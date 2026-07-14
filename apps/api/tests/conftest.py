"""Test harness: real Postgres + Redis (run `task dev` first).

- Dedicated DB (app_test) and Redis db 1 — never touches dev data.
- Tables created once per run; truncated + redis flushed between tests.
- Rate limiting disabled globally; the rate-limit test re-enables it.
"""

import os
from collections.abc import AsyncIterator
from urllib.parse import urlparse

# Environment MUST be set before any app import (settings are cached).
_DEV_DB = os.environ.get("DATABASE_URL", "postgresql+asyncpg://app:app@localhost:5432/app")
os.environ["DATABASE_URL"] = _DEV_DB.rsplit("/", 1)[0] + "/app_test"
_DEV_REDIS = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
os.environ["REDIS_URL"] = _DEV_REDIS.rsplit("/", 1)[0] + "/1"
os.environ["RATE_LIMIT_ENABLED"] = "false"
os.environ["ENVIRONMENT"] = "test"
# Deterministic directory auth regardless of the developer's .env
os.environ["AUTH_BACKEND"] = "stub"
os.environ["AUTH_STUB_USERS"] = "dev.user:DevPassw0rd!"
# Dedicated MinIO bucket — never touches the dev bucket
os.environ["S3_BUCKET"] = "app-starter-test"
# AI off in tests regardless of a developer's .env — no external LLM calls in CI
os.environ["AI_ENABLED"] = "false"

import asyncpg  # noqa: E402
import pytest  # noqa: E402
from httpx import ASGITransport, AsyncClient  # noqa: E402
from sqlalchemy import text  # noqa: E402

from app import db as app_db  # noqa: E402
from app import redis as app_redis  # noqa: E402
from app.main import create_app  # noqa: E402
from app.models import Base  # noqa: E402


async def _ensure_test_database() -> None:
    url = urlparse(os.environ["DATABASE_URL"].replace("postgresql+asyncpg", "postgresql"))
    admin = await asyncpg.connect(
        host=url.hostname, port=url.port, user=url.username, password=url.password, database="app"
    )
    try:
        exists = await admin.fetchval("SELECT 1 FROM pg_database WHERE datname = $1", "app_test")
        if not exists:
            await admin.execute('CREATE DATABASE "app_test"')
    finally:
        await admin.close()


@pytest.fixture(scope="session", autouse=True)
async def _infra() -> AsyncIterator[None]:
    await _ensure_test_database()
    engine = app_db.init_db()
    app_redis.init_redis()
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    from app.storage import get_storage_backend

    await get_storage_backend().ensure_bucket()
    yield
    await app_redis.dispose_redis()
    await app_db.dispose_db()


@pytest.fixture(autouse=True)
async def _clean_state(_infra: None) -> AsyncIterator[None]:
    yield
    engine = app_db._engine
    assert engine is not None
    async with engine.begin() as conn:
        # Derived from metadata so new tables are cleaned automatically;
        # seeded reference tables are re-populated by per-test fixtures.
        tables = ", ".join(f'"{t.name}"' for t in Base.metadata.sorted_tables)
        await conn.execute(text(f"TRUNCATE {tables} CASCADE"))
    await app_redis.get_redis().flushdb()


@pytest.fixture
async def client() -> AsyncIterator[AsyncClient]:
    app = create_app()
    transport = ASGITransport(app=app)
    async with AsyncClient(transport=transport, base_url="http://testserver") as c:
        yield c


@pytest.fixture
async def registered_user(client: AsyncClient) -> dict[str, str]:
    creds = {"email": "user@example.com", "password": "correct-horse-9"}
    resp = await client.post("/api/v1/auth/register", json=creds)
    assert resp.status_code == 201, resp.text
    return creds


async def login_mobile(client: AsyncClient, creds: dict[str, str]) -> dict[str, str]:
    resp = await client.post("/api/v1/auth/login", json={**creds, "client": "mobile"})
    assert resp.status_code == 200, resp.text
    body: dict[str, str] = resp.json()
    return body
