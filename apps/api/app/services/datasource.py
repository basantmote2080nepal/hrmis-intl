"""Data-source registry service — connect, slice, and query any SQL platform
through one uniform, read-only surface.

Engines are SYNC SQLAlchemy run via ``asyncio.to_thread``: async drivers do not
exist for every platform (Oracle/MSSQL), and these are short, row-capped,
timeout-bounded reads. Read-only is enforced per dialect where the server
supports it (Postgres/MySQL session flags); on other platforms the contract is
a read-only account + the sqlglot AST validation upstream.
"""

import asyncio
import datetime as dt
import uuid
from dataclasses import dataclass
from typing import Any

from sqlalchemy import Engine, create_engine, event, inspect, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import get_settings
from app.errors import NotFoundError, ServiceUnavailableError
from app.logging import get_logger
from app.models.data_source import DataSource
from app.repositories.data_source import DataSourceRepository
from app.services.crypto import decrypt_secret, encrypt_secret
from app.tenancy import current_tenant_id

logger = get_logger(__name__)

# dialect → SQLAlchemy driver URL prefix. oracle/mssql are wired but their
# drivers (oracledb / pymssql) are not installed by default — documented.
_DIALECT_DRIVERS: dict[str, str] = {
    "postgres": "postgresql+psycopg",
    "mysql": "mysql+pymysql",
    "mariadb": "mysql+pymysql",
    "oracle": "oracle+oracledb",
    "mssql": "mssql+pymssql",
    "sqlite": "sqlite",
}
# sqlglot dialect names (keys as above).
SQLGLOT_DIALECTS: dict[str, str] = {
    "postgres": "postgres",
    "mysql": "mysql",
    "mariadb": "mysql",
    "oracle": "oracle",
    "mssql": "tsql",
    "sqlite": "sqlite",
}
_DEFAULT_PORTS: dict[str, int] = {
    "postgres": 5432,
    "mysql": 3306,
    "mariadb": 3306,
    "oracle": 1521,
    "mssql": 1433,
}


@dataclass(frozen=True)
class SourceCtx:
    """Everything the SQL agent needs to query one source safely."""

    source_id: uuid.UUID
    name: str
    dialect: str  # registry dialect key
    sqlglot_dialect: str
    schema: str | None  # DB schema tables live in (e.g. "ai"); None = default
    schema_summary: str  # "TABLE x(col type, ...)" lines fed to the LLM
    allowed: dict[str, frozenset[str]]  # table → columns (validation allowlist)
    engine: Engine


def build_url(source: DataSource, password: str) -> str:
    prefix = _DIALECT_DRIVERS.get(source.dialect)
    if prefix is None:
        raise ServiceUnavailableError(f"Unsupported data source dialect: {source.dialect}")
    if source.dialect == "sqlite":
        # database holds the path (":memory:" or a file path) — demos/tests.
        return f"sqlite:///{source.database}" if source.database != ":memory:" else "sqlite://"
    port = source.port or _DEFAULT_PORTS.get(source.dialect)
    auth = f"{source.username}:{password}@" if source.username else ""
    return f"{prefix}://{auth}{source.host}:{port}/{source.database}"


def make_engine(source: DataSource, password: str) -> Engine:
    """Short-lived sync engine, read-only where the dialect supports it."""
    settings = get_settings()
    url = build_url(source, password)
    connect_args: dict[str, Any] = {}
    if source.dialect == "postgres":
        connect_args = {
            "connect_timeout": settings.datasource_connect_timeout_seconds,
            "options": f"-c default_transaction_read_only=on "
            f"-c statement_timeout={settings.ai_sql_statement_timeout_ms}",
        }
        schema = source.options.get("schema")
        if schema:
            connect_args["options"] += f" -c search_path={schema}"
    elif source.dialect in ("mysql", "mariadb"):
        connect_args = {"connect_timeout": settings.datasource_connect_timeout_seconds}
    engine = create_engine(url, pool_pre_ping=True, connect_args=connect_args)
    if source.dialect in ("mysql", "mariadb"):

        @event.listens_for(engine, "connect")
        def _mysql_read_only(dbapi_conn: Any, _record: Any) -> None:
            cursor = dbapi_conn.cursor()
            cursor.execute("SET SESSION TRANSACTION READ ONLY")
            cursor.close()

    return engine


def _password(source: DataSource) -> str:
    return decrypt_secret(source.password_encrypted) if source.password_encrypted else ""


def _sync_test(engine: Engine) -> None:
    with engine.connect() as conn:
        conn.execute(text("SELECT 1"))


def _sync_introspect(engine: Engine, schema: str | None) -> dict[str, list[dict[str, str]]]:
    inspector = inspect(engine)
    cache: dict[str, list[dict[str, str]]] = {}
    tables = inspector.get_table_names(schema=schema) + inspector.get_view_names(schema=schema)
    for table in sorted(tables):
        cols = inspector.get_columns(table, schema=schema)
        cache[table] = [{"name": c["name"], "type": str(c["type"]).lower()} for c in cols]
    return cache


class DataSourceService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._repo = DataSourceRepository(db)

    async def list_sources(self, *, enabled_only: bool = False) -> list[DataSource]:
        return await self._repo.list_all(enabled_only=enabled_only)

    async def get(self, source_id: uuid.UUID) -> DataSource:
        source = await self._repo.get_active(source_id)
        if source is None:
            raise NotFoundError("Data source not found")
        return source

    async def create(self, actor_id: uuid.UUID, *, password: str, **fields: Any) -> DataSource:
        encrypted = encrypt_secret(password) if password else ""
        source = DataSource(
            tenant_id=current_tenant_id(self._db), password_encrypted=encrypted, **fields
        )
        if source.is_default:
            await self._clear_other_defaults()
        self._repo.add(source)
        await self._db.flush()
        await self._db.commit()
        await self._db.refresh(source)
        logger.info("datasource_created", source=source.name, actor_id=str(actor_id))
        return source

    async def update(
        self, actor_id: uuid.UUID, source_id: uuid.UUID, changes: dict[str, Any]
    ) -> DataSource:
        source = await self.get(source_id)
        password = changes.pop("password", None)
        if password:  # None/empty → keep the stored one
            source.password_encrypted = encrypt_secret(password)
        if changes.get("is_default"):
            await self._clear_other_defaults()
        for key, value in changes.items():
            if value is not None:
                setattr(source, key, value)
        await self._db.commit()
        await self._db.refresh(source)
        logger.info("datasource_updated", source=source.name, actor_id=str(actor_id))
        return source

    async def delete(self, actor_id: uuid.UUID, source_id: uuid.UUID) -> None:
        source = await self.get(source_id)
        source.deleted_at = dt.datetime.now(dt.UTC)
        await self._db.commit()
        logger.info("datasource_deleted", source=source.name, actor_id=str(actor_id))

    async def _clear_other_defaults(self) -> None:
        for other in await self._repo.list_all():
            other.is_default = False

    async def test_connection(self, source_id: uuid.UUID) -> None:
        """SELECT 1 — raises ServiceUnavailableError with the driver's reason."""
        source = await self.get(source_id)
        engine = make_engine(source, _password(source))
        try:
            await asyncio.to_thread(_sync_test, engine)
        except Exception as exc:  # noqa: BLE001 — driver errors vary per platform
            raise ServiceUnavailableError(f"Connection failed: {exc}") from exc
        finally:
            engine.dispose()

    async def introspect(self, source_id: uuid.UUID) -> DataSource:
        """Refresh schema_cache from the live database."""
        source = await self.get(source_id)
        engine = make_engine(source, _password(source))
        try:
            cache = await asyncio.to_thread(_sync_introspect, engine, source.options.get("schema"))
        except Exception as exc:  # noqa: BLE001
            raise ServiceUnavailableError(f"Introspection failed: {exc}") from exc
        finally:
            engine.dispose()
        source.schema_cache = cache
        source.schema_refreshed_at = dt.datetime.now(dt.UTC)
        await self._db.commit()
        await self._db.refresh(source)
        logger.info("datasource_introspected", source=source.name, tables=len(cache))
        return source

    async def resolve_ctx(self, source_id: uuid.UUID | None) -> SourceCtx:
        """SourceCtx for the picked source (or the default). Introspects lazily
        on first use if the schema cache is empty."""
        source = (
            await self.get(source_id) if source_id is not None else await self._repo.get_default()
        )
        if source is None:
            raise ServiceUnavailableError("No default data source is configured")
        if not source.enabled:
            raise ServiceUnavailableError(f"Data source '{source.name}' is disabled")
        if not source.schema_cache:
            source = await self.introspect(source.id)
        return build_ctx(source)


def build_ctx(source: DataSource) -> SourceCtx:
    """SourceCtx from a (schema-cached) source row — pure, unit-testable."""
    sliced = {
        table: cols
        for table, cols in source.schema_cache.items()
        if not source.allowed_tables or table in source.allowed_tables
    }
    if not sliced:
        raise ServiceUnavailableError(
            f"Data source '{source.name}' exposes no tables — check the allowlist"
        )
    summary = "\n".join(
        f"TABLE {table}({', '.join(f'{c["name"]} {c["type"]}' for c in cols)})"
        for table, cols in sliced.items()
    )
    allowed = {t: frozenset(c["name"] for c in cols) for t, cols in sliced.items()}
    return SourceCtx(
        source_id=source.id,
        name=source.name,
        dialect=source.dialect,
        sqlglot_dialect=SQLGLOT_DIALECTS.get(source.dialect, "postgres"),
        schema=source.options.get("schema"),
        schema_summary=summary,
        allowed=allowed,
        engine=make_engine(source, _password(source)),
    )
