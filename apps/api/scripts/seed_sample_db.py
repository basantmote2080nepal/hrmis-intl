"""Build a bundled SQLite sample database and register it as a data source.

Usage: uv run python scripts/seed_sample_db.py
Gives Ask-database something to query with zero external setup. Idempotent:
skips if a source named "Sample Analytics DB" already exists.
"""

import asyncio
import sqlite3
import sys
import uuid
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.db import create_engine, create_session_factory  # noqa: E402
from app.services.datasource import DataSourceService  # noqa: E402

SOURCE_NAME = "Sample Analytics DB"
SAMPLE_DB = Path(__file__).resolve().parents[1] / "var" / "sample.db"

_SCHEMA = """
CREATE TABLE employees (
    id INTEGER PRIMARY KEY,
    full_name TEXT NOT NULL,
    department TEXT NOT NULL,
    role TEXT NOT NULL,
    salary INTEGER NOT NULL,
    hired_on TEXT NOT NULL
);
CREATE TABLE orders (
    id INTEGER PRIMARY KEY,
    customer TEXT NOT NULL,
    region TEXT NOT NULL,
    amount REAL NOT NULL,
    status TEXT NOT NULL,
    placed_on TEXT NOT NULL
);
INSERT INTO employees (full_name, department, role, salary, hired_on) VALUES
    ('Ava Stone', 'Engineering', 'Engineer', 95000, '2021-03-01'),
    ('Ben Cole', 'Engineering', 'Engineer', 88000, '2022-06-15'),
    ('Cara Lin', 'Sales', 'Manager', 102000, '2020-01-10'),
    ('Dan Ruiz', 'Sales', 'Rep', 61000, '2023-02-20'),
    ('Eve Ono', 'Support', 'Lead', 74000, '2021-09-05');
INSERT INTO orders (customer, region, amount, status, placed_on) VALUES
    ('Acme Co', 'North', 1200.00, 'paid', '2026-01-05'),
    ('Bolt Ltd', 'South', 450.50, 'paid', '2026-01-12'),
    ('Corp Inc', 'North', 3200.00, 'pending', '2026-02-01'),
    ('Delta LLC', 'East', 780.25, 'paid', '2026-02-18'),
    ('Echo Group', 'West', 2100.00, 'cancelled', '2026-03-02'),
    ('Foxtrot', 'North', 990.00, 'paid', '2026-03-10');
"""


def build_sqlite() -> None:
    SAMPLE_DB.parent.mkdir(parents=True, exist_ok=True)
    if SAMPLE_DB.exists():
        SAMPLE_DB.unlink()
    conn = sqlite3.connect(SAMPLE_DB)
    try:
        conn.executescript(_SCHEMA)
        conn.commit()
    finally:
        conn.close()


async def seed() -> None:
    build_sqlite()
    print(f"Built sample SQLite database: {SAMPLE_DB}")
    engine = create_engine()
    factory = create_session_factory(engine)
    try:
        async with factory() as session:
            service = DataSourceService(session)
            existing = await service.list_sources()
            if any(s.name == SOURCE_NAME for s in existing):
                print("Sample data source already registered — skipping.")
                return
            source = await service.create(
                uuid.uuid4(),
                password="",
                name=SOURCE_NAME,
                dialect="sqlite",
                host="",
                port=None,
                database=str(SAMPLE_DB),
                username="",
                options={},
                allowed_tables=[],
                enabled=True,
                is_default=True,
            )
            await service.introspect(source.id)
            print(f"Registered data source '{SOURCE_NAME}' (default) and introspected its schema.")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
    print("Done.")
