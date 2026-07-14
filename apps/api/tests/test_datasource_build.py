"""Pure builders in the data-source service — no DB, no live connection."""

import pytest

from app.errors import ServiceUnavailableError
from app.models.data_source import DataSource
from app.services.datasource import build_ctx, build_url


def test_build_url_sqlite_memory() -> None:
    source = DataSource(name="s", dialect="sqlite", database=":memory:")
    assert build_url(source, "") == "sqlite://"


def test_build_url_postgres() -> None:
    source = DataSource(
        name="s", dialect="postgres", host="db.host", port=5432, database="app", username="ro"
    )
    assert build_url(source, "pw") == "postgresql+psycopg://ro:pw@db.host:5432/app"


def test_build_url_mysql_default_port() -> None:
    source = DataSource(name="s", dialect="mysql", host="h", database="d", username="u")
    assert build_url(source, "p") == "mysql+pymysql://u:p@h:3306/d"


def test_build_url_unsupported_dialect_raises() -> None:
    source = DataSource(name="s", dialect="cassandra", database="d")
    with pytest.raises(ServiceUnavailableError):
        build_url(source, "")


def test_build_ctx_slices_and_summarizes() -> None:
    source = DataSource(
        name="Sample",
        dialect="sqlite",
        database=":memory:",
        options={},
        allowed_tables=["employees"],
        schema_cache={
            "employees": [{"name": "id", "type": "integer"}, {"name": "name", "type": "text"}],
            "secrets": [{"name": "token", "type": "text"}],
        },
    )
    ctx = build_ctx(source)
    try:
        assert "TABLE employees(id integer, name text)" in ctx.schema_summary
        assert "secrets" not in ctx.schema_summary  # sliced out by the allowlist
        assert ctx.allowed == {"employees": frozenset({"id", "name"})}
    finally:
        ctx.engine.dispose()


def test_build_ctx_no_tables_raises() -> None:
    source = DataSource(
        name="Empty", dialect="sqlite", database=":memory:", allowed_tables=[], schema_cache={}
    )
    with pytest.raises(ServiceUnavailableError):
        build_ctx(source)
