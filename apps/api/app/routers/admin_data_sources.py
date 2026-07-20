"""Admin CRUD for external data sources. Route names are contract
(operationIds → orval hooks): admin_data_sources_<verb>."""

import uuid

from fastapi import APIRouter, Request

from app.dependencies import DataSourcesManageDep, TenantDbDep
from app.rate_limit import limiter
from app.schemas.common import Message
from app.schemas.data_source import (
    DataSourceCreate,
    DataSourceRead,
    DataSourceUpdate,
)
from app.services.datasource import DataSourceService

router = APIRouter(prefix="/admin/data-sources", tags=["data-sources"])


@router.get("", response_model=list[DataSourceRead])
async def admin_data_sources_list(
    identity: DataSourcesManageDep, db: TenantDbDep
) -> list[DataSourceRead]:
    sources = await DataSourceService(db).list_sources()
    return [DataSourceRead.model_validate(s) for s in sources]


@router.post("", response_model=DataSourceRead, status_code=201)
@limiter.limit("30/minute")
async def admin_data_sources_create(
    request: Request, payload: DataSourceCreate, identity: DataSourcesManageDep, db: TenantDbDep
) -> DataSourceRead:
    fields = payload.model_dump(exclude={"password"})
    source = await DataSourceService(db).create(
        identity.user.id, password=payload.password, **fields
    )
    return DataSourceRead.model_validate(source)


@router.patch("/{source_id}", response_model=DataSourceRead)
@limiter.limit("30/minute")
async def admin_data_sources_update(
    request: Request,
    source_id: uuid.UUID,
    payload: DataSourceUpdate,
    identity: DataSourcesManageDep,
    db: TenantDbDep,
) -> DataSourceRead:
    changes = payload.model_dump(exclude_unset=True)
    source = await DataSourceService(db).update(identity.user.id, source_id, changes)
    return DataSourceRead.model_validate(source)


@router.delete("/{source_id}", status_code=204)
@limiter.limit("30/minute")
async def admin_data_sources_delete(
    request: Request, source_id: uuid.UUID, identity: DataSourcesManageDep, db: TenantDbDep
) -> None:
    await DataSourceService(db).delete(identity.user.id, source_id)


@router.post("/{source_id}/test", response_model=Message)
@limiter.limit("30/minute")
async def admin_data_sources_test(
    request: Request, source_id: uuid.UUID, identity: DataSourcesManageDep, db: TenantDbDep
) -> Message:
    # Raises 503 with the driver's reason on failure.
    await DataSourceService(db).test_connection(source_id)
    return Message(message="Connection OK")


@router.post("/{source_id}/introspect", response_model=DataSourceRead)
@limiter.limit("30/minute")
async def admin_data_sources_introspect(
    request: Request, source_id: uuid.UUID, identity: DataSourcesManageDep, db: TenantDbDep
) -> DataSourceRead:
    source = await DataSourceService(db).introspect(source_id)
    return DataSourceRead.model_validate(source)
