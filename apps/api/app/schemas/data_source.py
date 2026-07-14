import uuid
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

# sqlite is demo/test-oriented; the rest are enterprise platforms (ADR 0007).
SourceDialect = Literal["postgres", "mysql", "mariadb", "oracle", "mssql", "sqlite"]


class ColumnInfo(BaseModel):
    name: str
    type: str


class DataSourceRead(BaseModel):
    """Password is NEVER exposed — not even masked."""

    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    dialect: SourceDialect
    host: str
    port: int | None
    database: str
    username: str
    options: dict[str, str]
    allowed_tables: list[str]
    schema_cache: dict[str, list[ColumnInfo]]
    schema_refreshed_at: datetime | None
    enabled: bool
    is_default: bool
    created_at: datetime


class DataSourceCreate(BaseModel):
    name: str = Field(min_length=1, max_length=120)
    dialect: SourceDialect
    host: str = Field(default="", max_length=255)
    port: int | None = Field(default=None, ge=1, le=65535)
    database: str = Field(min_length=1, max_length=255)
    username: str = Field(default="", max_length=120)
    # Read-only account's password; encrypted at rest, never returned.
    password: str = Field(default="", max_length=512)
    options: dict[str, str] = Field(default_factory=dict)
    allowed_tables: list[str] = Field(default_factory=list)
    enabled: bool = True
    is_default: bool = False


class DataSourceUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=120)
    host: str | None = Field(default=None, max_length=255)
    port: int | None = Field(default=None, ge=1, le=65535)
    database: str | None = Field(default=None, min_length=1, max_length=255)
    username: str | None = Field(default=None, max_length=120)
    # None/empty → keep the stored password.
    password: str | None = Field(default=None, max_length=512)
    options: dict[str, str] | None = None
    allowed_tables: list[str] | None = None
    enabled: bool | None = None
    is_default: bool | None = None


class SourceOption(BaseModel):
    """What the Ask-database picker needs — nothing sensitive."""

    id: uuid.UUID
    name: str
    dialect: SourceDialect
    is_default: bool
