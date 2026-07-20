"""Seed a demo tenant with users, companies, legal entities, and employees.

Usage: uv run python scripts/seed_hrmis_demo.py
Idempotent: skips if the 'meridian-demo' tenant already exists.

Demo login (all users share one password): admin@demo.meridianhr.ae / Demo-Passw0rd!
"""

import asyncio
import sys
import uuid
from datetime import date, timedelta
from decimal import Decimal
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import select  # noqa: E402

from app.db import create_engine, create_session_factory  # noqa: E402
from app.models.legal_entity import Jurisdiction  # noqa: E402
from app.models.tenant import Tenant  # noqa: E402
from app.models.user import User, UserRole  # noqa: E402
from app.schemas.company import CompanyCreate  # noqa: E402
from app.schemas.employee import EmployeeCreate  # noqa: E402
from app.schemas.leave import LeaveRequestCreate, LeaveTypeCreate  # noqa: E402
from app.schemas.legal_entity import LegalEntityCreate  # noqa: E402
from app.services import security  # noqa: E402
from app.services.company import CompanyService  # noqa: E402
from app.services.employee import EmployeeService  # noqa: E402
from app.services.leave import LeaveService  # noqa: E402
from app.services.legal_entity import LegalEntityService  # noqa: E402
from app.tenancy import arm_tenant  # noqa: E402

_PASSWORD = "Demo-Passw0rd!"  # noqa: S105 — demo seed only
_DEMO_SLUG = "meridian-demo"

# UAE Federal Decree-Law No. 33 of 2021 leave entitlements (days/year, paid).
_LEAVE_TYPES: list[tuple[str, int, bool]] = [
    ("Annual Leave", 30, True),
    ("Sick Leave", 90, True),
    ("Maternity Leave", 60, True),
    ("Parental Leave", 5, True),
    ("Bereavement Leave", 5, True),
    ("Hajj Leave", 30, False),
]

_DEMO_USERS: list[tuple[str, str, UserRole]] = [
    ("admin@demo.meridianhr.ae", "Aisha Rahman", UserRole.HR_MANAGER),
    ("ops@demo.meridianhr.ae", "Omar Farouk", UserRole.OPS_MANAGER),
    ("accounts@demo.meridianhr.ae", "Priya Nair", UserRole.ACCOUNTS),
    ("supervisor@demo.meridianhr.ae", "Sara Khan", UserRole.SUPERVISOR),
    ("pro@demo.meridianhr.ae", "Rashid Ali", UserRole.PRO),
    ("employee@demo.meridianhr.ae", "John Dela Cruz", UserRole.EMPLOYEE),
]

_FIRST = ["Rita", "Amir", "Chen", "Fatima", "Diego", "Nadia", "Sami", "Grace", "Yusuf", "Lina"]
_LAST = ["Shrestha", "Khan", "Wong", "Haddad", "Silva", "Ali", "Kumar", "Osei", "Reyes", "Farah"]
_NATIONALITIES = ["AE", "IN", "PH", "NP", "EG", "PK", "GB", "AE", "BD", "LK"]
_DEPTS = ["Operations", "Finance", "HR", "Facilities", "Security"]
_DESIGS = ["Technician", "Supervisor", "Accountant", "Cleaner", "Driver", "Coordinator"]


def _expiry(index: int, base: date) -> date | None:
    """Cluster expiries so all severity tiers (≤14 / ≤30 / ≤60) light up."""
    bucket = index % 5
    return {
        0: base + timedelta(days=10),
        1: base + timedelta(days=25),
        2: base + timedelta(days=50),
        3: base + timedelta(days=400),
    }.get(bucket)  # bucket 4 → None (no expiry recorded)


def _employees_for(
    entity_id: uuid.UUID, prefix: str, count: int, today: date
) -> list[EmployeeCreate]:
    employees: list[EmployeeCreate] = []
    for i in range(count):
        base_salary = 500_000 + (i % 8) * 150_000  # 5,000–15,500 AED in fils
        employees.append(
            EmployeeCreate(
                legal_entity_id=entity_id,
                employee_no=f"{prefix}-{i + 1:03d}",
                first_name=_FIRST[i % len(_FIRST)],
                last_name=_LAST[i % len(_LAST)],
                email=f"{prefix.lower()}{i + 1}@demo.meridianhr.ae",
                nationality=_NATIONALITIES[i % len(_NATIONALITIES)],
                designation=_DESIGS[i % len(_DESIGS)],
                department=_DEPTS[i % len(_DEPTS)],
                date_joined=today - timedelta(days=365 * (i % 8) + 30),
                basic_salary_fils=Decimal(base_salary),
                allowances_fils=Decimal(base_salary // 4),
                visa_expiry_date=_expiry(i, today),
                emirates_id_expiry_date=_expiry(i + 2, today),
                labour_card_expiry_date=_expiry(i + 3, today),
                passport_expiry_date=today + timedelta(days=900),
            )
        )
    return employees


async def seed() -> None:
    engine = create_engine()
    factory = create_session_factory(engine)
    today = date.today()
    try:
        async with factory() as session:
            existing = (
                await session.execute(select(Tenant).where(Tenant.slug == _DEMO_SLUG))
            ).scalar_one_or_none()
            if existing is not None:
                print("Demo tenant already present — skipping seed.")
                return

            tenant = Tenant(name="Meridian Demo", slug=_DEMO_SLUG, feature_flags={"ai": False})
            session.add(tenant)
            await session.flush()

            admin_user = User(
                tenant_id=tenant.id,
                email=_DEMO_USERS[0][0],
                password_hash=security.hash_password(_PASSWORD),
                full_name=_DEMO_USERS[0][1],
                role=_DEMO_USERS[0][2],
            )
            session.add(admin_user)
            for email, full_name, role in _DEMO_USERS[1:]:
                session.add(
                    User(
                        tenant_id=tenant.id,
                        email=email,
                        password_hash=security.hash_password(_PASSWORD),
                        full_name=full_name,
                        role=role,
                    )
                )
            await session.commit()
            await session.refresh(admin_user)

            # Everything below is tenant-scoped — arm the RLS GUC once.
            await arm_tenant(session, tenant.id)
            company = await CompanyService(session).create(CompanyCreate(name="Acme Group"))

            entities = LegalEntityService(session)
            mainland = await entities.create(
                LegalEntityCreate(
                    company_id=company.id,
                    name="Acme Trading LLC",
                    jurisdiction=Jurisdiction.MAINLAND_MOHRE,
                    trade_license_no="CN-1029384",
                )
            )
            difc = await entities.create(
                LegalEntityCreate(
                    company_id=company.id,
                    name="Acme Capital DIFC",
                    jurisdiction=Jurisdiction.DIFC,
                    trade_license_no="DIFC-5566",
                )
            )

            employee_service = EmployeeService(session)
            first_employee = None
            for payload in _employees_for(mainland.id, "AT", 20, today):
                created = await employee_service.create(payload)
                if first_employee is None:
                    first_employee = created
            for payload in _employees_for(difc.id, "AC", 10, today):
                await employee_service.create(payload)

            # UAE Labour Law leave types + a couple sample requests.
            leave_service = LeaveService(session)
            for name, days, paid in _LEAVE_TYPES:
                await leave_service.create_type(
                    LeaveTypeCreate(name=name, days_per_year=days, is_paid=paid)
                )
            if first_employee is not None:
                annual = (await leave_service.list_types(None, 50))[0]
                annual_id = next(t.id for t in annual if t.name == "Annual Leave")
                approved = await leave_service.create_request(
                    LeaveRequestCreate(
                        employee_id=first_employee.id,
                        leave_type_id=annual_id,
                        start_date=today - timedelta(days=20),
                        end_date=today - timedelta(days=16),
                        reason="Family visit",
                    )
                )
                await leave_service.approve(approved.id, admin_user.id)
                await leave_service.create_request(
                    LeaveRequestCreate(
                        employee_id=first_employee.id,
                        leave_type_id=annual_id,
                        start_date=today + timedelta(days=30),
                        end_date=today + timedelta(days=34),
                        reason="Vacation",
                    )
                )

            print(
                f"Seeded tenant '{tenant.name}': {len(_DEMO_USERS)} users, 1 company, "
                "2 legal entities, 30 employees, leave types."
            )
            print(f"Login: {_DEMO_USERS[0][0]} / {_PASSWORD}")
    finally:
        await engine.dispose()


if __name__ == "__main__":
    asyncio.run(seed())
    print("Done.")
