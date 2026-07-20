import uuid
from datetime import date, datetime
from decimal import Decimal

from pydantic import BaseModel, Field

from app.models.employee import ContractType, Employee, EmployeeStatus


class EmployeeCreate(BaseModel):
    legal_entity_id: uuid.UUID
    employee_no: str = Field(min_length=1, max_length=32)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: str = Field(default="", max_length=320)
    nationality: str = Field(min_length=2, max_length=2)
    designation: str = Field(default="", max_length=150)
    department: str = Field(default="", max_length=150)
    manager_id: uuid.UUID | None = None
    contract_type: ContractType = ContractType.UNLIMITED
    date_joined: date
    date_of_birth: date | None = None
    # Money in fils (minor units) — integers, never floats.
    basic_salary_fils: Decimal = Field(ge=0)
    allowances_fils: Decimal = Field(default=Decimal(0), ge=0)
    status: EmployeeStatus = EmployeeStatus.ACTIVE
    visa_expiry_date: date | None = None
    emirates_id_expiry_date: date | None = None
    labour_card_expiry_date: date | None = None
    passport_expiry_date: date | None = None


class EmployeeUpdate(BaseModel):
    first_name: str | None = Field(default=None, min_length=1, max_length=100)
    last_name: str | None = Field(default=None, min_length=1, max_length=100)
    email: str | None = Field(default=None, max_length=320)
    designation: str | None = Field(default=None, max_length=150)
    department: str | None = Field(default=None, max_length=150)
    manager_id: uuid.UUID | None = None
    contract_type: ContractType | None = None
    basic_salary_fils: Decimal | None = Field(default=None, ge=0)
    allowances_fils: Decimal | None = Field(default=None, ge=0)
    status: EmployeeStatus | None = None
    visa_expiry_date: date | None = None
    emirates_id_expiry_date: date | None = None
    labour_card_expiry_date: date | None = None
    passport_expiry_date: date | None = None


class EmployeeRead(BaseModel):
    """Directory/profile view. Compensation fields are None unless the caller holds
    COMPENSATION_VIEW — redaction is decided in the service, never the frontend
    (ADR-0002). Money is fils, surfaced as strings (the money rule)."""

    id: uuid.UUID
    legal_entity_id: uuid.UUID
    employee_no: str
    first_name: str
    last_name: str
    email: str
    nationality: str
    designation: str
    department: str
    manager_id: uuid.UUID | None
    contract_type: ContractType
    date_joined: date
    date_of_birth: date | None
    status: EmployeeStatus
    visa_expiry_date: date | None
    emirates_id_expiry_date: date | None
    labour_card_expiry_date: date | None
    passport_expiry_date: date | None
    created_at: datetime
    # None when redacted (caller lacks COMPENSATION_VIEW).
    basic_salary_fils: str | None
    allowances_fils: str | None

    @classmethod
    def from_model(cls, emp: Employee, *, include_comp: bool) -> "EmployeeRead":
        return cls(
            id=emp.id,
            legal_entity_id=emp.legal_entity_id,
            employee_no=emp.employee_no,
            first_name=emp.first_name,
            last_name=emp.last_name,
            email=emp.email,
            nationality=emp.nationality,
            designation=emp.designation,
            department=emp.department,
            manager_id=emp.manager_id,
            contract_type=emp.contract_type,
            date_joined=emp.date_joined,
            date_of_birth=emp.date_of_birth,
            status=emp.status,
            visa_expiry_date=emp.visa_expiry_date,
            emirates_id_expiry_date=emp.emirates_id_expiry_date,
            labour_card_expiry_date=emp.labour_card_expiry_date,
            passport_expiry_date=emp.passport_expiry_date,
            created_at=emp.created_at,
            # fils are whole minor units — int() avoids Decimal exponent formatting.
            basic_salary_fils=str(int(emp.basic_salary_fils)) if include_comp else None,
            allowances_fils=str(int(emp.allowances_fils)) if include_comp else None,
        )
