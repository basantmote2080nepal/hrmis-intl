import uuid
from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.models.user import UserRole


class UserSelfUpdate(BaseModel):
    """Fields a user may edit on their own profile (never role)."""

    full_name: str | None = Field(default=None, min_length=1, max_length=200)


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    email: EmailStr
    is_active: bool
    created_at: datetime
    full_name: str
    role: UserRole
    employee_id: str | None
    # None for platform SuperAdmins that belong to no tenant.
    tenant_id: uuid.UUID | None
