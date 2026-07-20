"""Legal entity endpoints — THIN. Reads (incl. policies + dashboard): any tenant
user. Writes: COMPANIES_MANAGE. Route names are the API contract."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.dependencies import (
    CompaniesManageDep,
    CurrentIdentityDep,
    DashboardServiceDep,
    LegalEntityServiceDep,
)
from app.pagination import CursorPage
from app.rate_limit import limiter
from app.schemas.dashboard import DashboardRead
from app.schemas.jurisdiction import JurisdictionPolicyRead
from app.schemas.legal_entity import (
    LegalEntityCreate,
    LegalEntityRead,
    LegalEntityUpdate,
)

router = APIRouter(prefix="/legal-entities", tags=["legal-entities"])


@router.get("", response_model=CursorPage[LegalEntityRead])
async def legal_entities_list(
    entities: LegalEntityServiceDep,
    _identity: CurrentIdentityDep,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[LegalEntityRead]:
    items, next_cursor = await entities.list_page(cursor, limit)
    return CursorPage(items=items, next_cursor=next_cursor)


@router.post("", response_model=LegalEntityRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def legal_entities_create(
    request: Request,
    payload: LegalEntityCreate,
    entities: LegalEntityServiceDep,
    _identity: CompaniesManageDep,
) -> LegalEntityRead:
    return await entities.create(payload)


@router.get("/{entity_id}", response_model=LegalEntityRead)
async def legal_entities_get(
    entity_id: uuid.UUID, entities: LegalEntityServiceDep, _identity: CurrentIdentityDep
) -> LegalEntityRead:
    return await entities.get(entity_id)


@router.patch("/{entity_id}", response_model=LegalEntityRead)
async def legal_entities_update(
    entity_id: uuid.UUID,
    payload: LegalEntityUpdate,
    entities: LegalEntityServiceDep,
    _identity: CompaniesManageDep,
) -> LegalEntityRead:
    return await entities.update(entity_id, payload)


@router.delete("/{entity_id}", status_code=status.HTTP_204_NO_CONTENT)
async def legal_entities_delete(
    entity_id: uuid.UUID, entities: LegalEntityServiceDep, _identity: CompaniesManageDep
) -> None:
    await entities.delete(entity_id)


@router.get("/{entity_id}/policies", response_model=JurisdictionPolicyRead)
async def legal_entities_policies(
    entity_id: uuid.UUID, entities: LegalEntityServiceDep, _identity: CurrentIdentityDep
) -> JurisdictionPolicyRead:
    """The applicable-policies payload the jurisdiction-conditional UI reads from."""
    return await entities.get_policies(entity_id)


@router.get("/{entity_id}/dashboard", response_model=DashboardRead)
async def legal_entities_dashboard(
    entity_id: uuid.UUID, dashboard: DashboardServiceDep, _identity: CurrentIdentityDep
) -> DashboardRead:
    return await dashboard.build(entity_id)
