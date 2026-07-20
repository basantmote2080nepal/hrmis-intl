"""Company endpoints — THIN. Route names are the API contract (operationIds →
orval hooks). Reads: any tenant user (entity switcher needs them). Writes:
COMPANIES_MANAGE."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Query, Request, status

from app.dependencies import CompaniesManageDep, CompanyServiceDep, CurrentIdentityDep
from app.pagination import CursorPage
from app.rate_limit import limiter
from app.schemas.company import CompanyCreate, CompanyRead, CompanyUpdate

router = APIRouter(prefix="/companies", tags=["companies"])


@router.get("", response_model=CursorPage[CompanyRead])
async def companies_list(
    companies: CompanyServiceDep,
    _identity: CurrentIdentityDep,
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
) -> CursorPage[CompanyRead]:
    items, next_cursor = await companies.list_page(cursor, limit)
    return CursorPage(items=items, next_cursor=next_cursor)


@router.post("", response_model=CompanyRead, status_code=status.HTTP_201_CREATED)
@limiter.limit("30/minute")
async def companies_create(
    request: Request,
    payload: CompanyCreate,
    companies: CompanyServiceDep,
    _identity: CompaniesManageDep,
) -> CompanyRead:
    return await companies.create(payload)


@router.get("/{company_id}", response_model=CompanyRead)
async def companies_get(
    company_id: uuid.UUID, companies: CompanyServiceDep, _identity: CurrentIdentityDep
) -> CompanyRead:
    return await companies.get(company_id)


@router.patch("/{company_id}", response_model=CompanyRead)
async def companies_update(
    company_id: uuid.UUID,
    payload: CompanyUpdate,
    companies: CompanyServiceDep,
    _identity: CompaniesManageDep,
) -> CompanyRead:
    return await companies.update(company_id, payload)


@router.delete("/{company_id}", status_code=status.HTTP_204_NO_CONTENT)
async def companies_delete(
    company_id: uuid.UUID, companies: CompanyServiceDep, _identity: CompaniesManageDep
) -> None:
    await companies.delete(company_id)
