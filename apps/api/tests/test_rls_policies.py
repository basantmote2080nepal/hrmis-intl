"""Row-Level-Security guard rails (ADR-0002).

These tests are the safety net that makes RLS trustworthy:
- every TenantMixin table has FORCE RLS + the tenant_isolation policy,
- the migrations install the same policies (catches "new table, forgot the policy"),
- isolation actually holds across tenants through the runtime (app_rt) role,
- a write for the wrong tenant is rejected by WITH CHECK.
"""

import os
import subprocess
import uuid
from pathlib import Path
from urllib.parse import urlparse

import asyncpg
import pytest
from httpx import AsyncClient
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app import db as app_db
from app.models import Base
from app.models.document import Document
from app.tenancy import arm_tenant, tenant_tables

_TENANT_TABLE_NAMES = [t.name for t in tenant_tables(Base.metadata)]


async def _new_tenant(slug: str) -> uuid.UUID:
    """Insert a tenant via the runtime role (tenants is not RLS-scoped)."""
    assert app_db._session_factory is not None
    tenant_id = uuid.uuid4()
    async with app_db._session_factory() as session:
        await session.execute(
            text(
                "INSERT INTO tenants (id, name, slug, feature_flags, is_active,"
                " created_at, updated_at)"
                " VALUES (:id, :name, :slug, '{}', true, now(), now())"
            ),
            {"id": tenant_id, "name": slug, "slug": slug},
        )
        await session.commit()
    return tenant_id


async def _set_user_tenant(email: str, tenant_id: uuid.UUID) -> None:
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        await session.execute(
            text("UPDATE users SET tenant_id = :tid WHERE email = :email"),
            {"tid": tenant_id, "email": email.lower()},
        )
        await session.commit()


async def _register_login(client: AsyncClient, email: str, tenant_id: uuid.UUID) -> str:
    creds = {"email": email, "password": "correct-horse-9"}
    resp = await client.post("/api/v1/auth/register", json=creds)
    assert resp.status_code == 201, resp.text
    await _set_user_tenant(email, tenant_id)
    # Give the user an editor-grade role so they can create documents.
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        await session.execute(
            text("UPDATE users SET role = 'ops_manager' WHERE email = :email"),
            {"email": email.lower()},
        )
        await session.commit()
    login = await client.post("/api/v1/auth/login", json={**creds, "client": "mobile"})
    assert login.status_code == 200, login.text
    return str(login.json()["access_token"])


def _auth(token: str) -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


async def test_every_tenant_table_has_forced_rls() -> None:
    assert _TENANT_TABLE_NAMES, "no tenant tables discovered"
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        for table in _TENANT_TABLE_NAMES:
            flags = (
                await session.execute(
                    text(
                        "SELECT relrowsecurity, relforcerowsecurity FROM pg_class"
                        " WHERE relname = :t AND relnamespace = 'public'::regnamespace"
                    ),
                    {"t": table},
                )
            ).one()
            assert flags[0] is True, f"{table}: ROW LEVEL SECURITY not enabled"
            assert flags[1] is True, f"{table}: FORCE ROW LEVEL SECURITY not set"

            policy = (
                await session.execute(
                    text(
                        "SELECT qual, with_check FROM pg_policies"
                        " WHERE tablename = :t AND policyname = 'tenant_isolation'"
                    ),
                    {"t": table},
                )
            ).one_or_none()
            assert policy is not None, f"{table}: tenant_isolation policy missing"
            assert policy[0] and "tenant_id" in policy[0], f"{table}: USING clause wrong"
            assert policy[1] and "tenant_id" in policy[1], f"{table}: WITH CHECK clause wrong"


async def test_rls_blocks_cross_tenant(client: AsyncClient) -> None:
    tenant_a = await _new_tenant("tenant-a")
    tenant_b = await _new_tenant("tenant-b")
    token_a = await _register_login(client, "alice@a.example.com", tenant_a)
    token_b = await _register_login(client, "bob@b.example.com", tenant_b)

    created = await client.post(
        "/api/v1/documents",
        headers=_auth(token_a),
        data={"title": "Tenant A secret"},
        files={"file": ("a.txt", b"tenant a only", "text/plain")},
    )
    assert created.status_code == 201, created.text
    doc_id = created.json()["id"]

    # Tenant B sees nothing of tenant A's.
    listed_b = await client.get("/api/v1/documents", headers=_auth(token_b))
    assert listed_b.status_code == 200
    assert listed_b.json()["items"] == []
    got_b = await client.get(f"/api/v1/documents/{doc_id}", headers=_auth(token_b))
    assert got_b.status_code == 404

    # Tenant A still sees its own.
    listed_a = await client.get("/api/v1/documents", headers=_auth(token_a))
    assert len(listed_a.json()["items"]) == 1

    # A raw runtime query with NO tenant GUC set returns zero rows (fails closed).
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        count = (await session.execute(text("SELECT count(*) FROM documents"))).scalar_one()
        assert count == 0


async def test_write_with_wrong_tenant_rejected(client: AsyncClient) -> None:
    tenant_a = await _new_tenant("tenant-wc-a")
    tenant_b = await _new_tenant("tenant-wc-b")
    assert app_db._session_factory is not None
    async with app_db._session_factory() as session:
        await arm_tenant(session, tenant_a)
        session.add(
            Document(
                tenant_id=tenant_b,  # armed for A, writing B — WITH CHECK must reject
                title="mismatch",
                description="",
                file_key="k",
                file_name="f",
                content_type="text/plain",
                size_bytes=1,
                content_text="",
                tags="",
            )
        )
        with pytest.raises(DBAPIError):
            await session.commit()


def _owner_params(database: str) -> dict[str, object]:
    url = urlparse(os.environ["DATABASE_MIGRATE_URL"].replace("postgresql+asyncpg", "postgresql"))
    return {
        "host": url.hostname,
        "port": url.port,
        "user": url.username,
        "password": url.password,
        "database": database,
    }


def _scratch_url(base_env_key: str, database: str) -> str:
    raw = os.environ[base_env_key]
    return raw.rsplit("/", 1)[0] + "/" + database


async def test_migrations_install_rls() -> None:
    """Build a scratch DB from `alembic upgrade head` and prove the same policies
    land — catches a new TenantMixin table whose migration forgot the policy."""
    scratch = "app_rls_migcheck"
    admin = await asyncpg.connect(**_owner_params("app"))  # type: ignore[arg-type]
    try:
        await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
        await admin.execute(f'CREATE DATABASE "{scratch}"')
    finally:
        await admin.close()

    api_dir = Path(__file__).resolve().parents[1]  # noqa: ASYNC240
    env = {
        **os.environ,
        "DATABASE_MIGRATE_URL": _scratch_url("DATABASE_MIGRATE_URL", scratch),
        "DATABASE_URL": _scratch_url("DATABASE_URL", scratch),
    }
    try:
        result = subprocess.run(  # noqa: S603, ASYNC221
            ["uv", "run", "alembic", "upgrade", "head"],  # noqa: S607
            cwd=api_dir,
            env=env,
            capture_output=True,
            text=True,
            timeout=180,
        )
        assert result.returncode == 0, result.stderr

        check = await asyncpg.connect(**_owner_params(scratch))  # type: ignore[arg-type]
        try:
            for table in _TENANT_TABLE_NAMES:
                policy = await check.fetchrow(
                    "SELECT qual, with_check FROM pg_policies"
                    " WHERE tablename = $1 AND policyname = 'tenant_isolation'",
                    table,
                )
                assert policy is not None, f"migration missing RLS policy for {table}"
        finally:
            await check.close()
    finally:
        admin = await asyncpg.connect(**_owner_params("app"))  # type: ignore[arg-type]
        try:
            await admin.execute(f'DROP DATABASE IF EXISTS "{scratch}" WITH (FORCE)')
        finally:
            await admin.close()
