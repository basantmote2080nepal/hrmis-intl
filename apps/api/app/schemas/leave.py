import uuid
from datetime import date, datetime

from pydantic import BaseModel, ConfigDict, Field

from app.models.leave_request import LeaveStatus


class LeaveTypeCreate(BaseModel):
    name: str = Field(min_length=1, max_length=100)
    days_per_year: int = Field(ge=0)  # 0 = uncapped
    is_paid: bool = True


class LeaveTypeRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    name: str
    days_per_year: int
    is_paid: bool
    created_at: datetime


class LeaveRequestCreate(BaseModel):
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    reason: str = Field(default="", max_length=500)


class LeaveRequestRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: uuid.UUID
    employee_id: uuid.UUID
    leave_type_id: uuid.UUID
    start_date: date
    end_date: date
    days: int
    reason: str
    status: LeaveStatus
    decided_by: uuid.UUID | None
    decided_at: datetime | None
    created_at: datetime


class LeaveBalanceLine(BaseModel):
    leave_type_id: uuid.UUID
    leave_type_name: str
    is_paid: bool
    uncapped: bool
    entitlement: int
    used: int
    remaining: int


class LeaveBalanceRead(BaseModel):
    year: int
    lines: list[LeaveBalanceLine]
