import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.legal_entity import Jurisdiction


class LegalEntityCreate(BaseModel):
    company_id: uuid.UUID
    name: str = Field(min_length=1, max_length=200)
    jurisdiction: Jurisdiction
    trade_license_no: str = Field(default="", max_length=100)


class LegalEntityUpdate(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=200)
    jurisdiction: Jurisdiction | None = None
    trade_license_no: str | None = Field(default=None, max_length=100)


class LegalEntityRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    company_id: uuid.UUID
    name: str
    jurisdiction: Jurisdiction
    trade_license_no: str
    created_at: datetime
