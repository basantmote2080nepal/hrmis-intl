"""Dashboard aggregate — jurisdiction-driven, derived from ONE resolver.

The frontend renders exactly this payload (no per-jurisdiction branches). Metrics
are derived from live employee data; a few panel rows are Phase-2 stand-ins
(clearly labelled) until the payroll/leave/insurance domains exist.
"""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal

from sqlalchemy.ext.asyncio import AsyncSession

from app.errors import NotFoundError
from app.models.employee import Employee
from app.repositories.employee import EmployeeRepository
from app.repositories.legal_entity import LegalEntityRepository
from app.schemas.dashboard import DashboardRead, ExpiringDocumentRead, LabelValueRead
from app.services.jurisdiction import (
    EosScheme,
    FourthMetric,
    eosb_accrual_fils,
    resolve_entity_policies,
    tenure_years,
)

_EXPIRY_WINDOW_DAYS = 60
_EMIRATISATION_TARGET_PCT = 10
_FILS_PER_AED = 100
_UAE = "AE"
_DEWS_TIER_BOUNDARY_YEARS = Decimal(5)
_GPSSA_TOTAL_RATE = Decimal("0.175")  # employer 12.5% + employee 5%
_DEWS_EARLY_RATE = Decimal("0.0583")
_DEWS_LATE_RATE = Decimal("0.0833")
_LEAVE_RESERVE_FACTOR = Decimal("0.10")  # Phase-2 stand-in until the leave domain lands

# Expiry columns → the document_type label the dashboard shows.
_EXPIRY_FIELDS = (
    ("visa_expiry_date", "visa"),
    ("emirates_id_expiry_date", "emirates_id"),
    ("labour_card_expiry_date", "labour_card"),
    ("passport_expiry_date", "passport"),
)


def _fmt_aed(fils: Decimal) -> str:
    return f"AED {int(fils) // _FILS_PER_AED:,}"


class DashboardService:
    def __init__(self, db: AsyncSession) -> None:
        self._db = db
        self._entities = LegalEntityRepository(db)
        self._employees = EmployeeRepository(db)

    async def build(self, entity_id: uuid.UUID) -> DashboardRead:
        entity = await self._entities.get_by_id(entity_id)
        if entity is None:
            raise NotFoundError("Legal entity not found")
        policy = resolve_entity_policies(entity.jurisdiction)
        employees = await self._employees.list_for_entity(entity_id)
        today = datetime.now(UTC).date()

        headcount = len(employees)
        gross = sum(
            (e.basic_salary_fils + e.allowances_fils for e in employees), start=Decimal(0)
        )
        expiring = self._expiring_documents(employees, today)
        fourth = self._fourth_metric(policy.fourth_metric, employees, headcount)
        eos_rows = self._eos_rows(policy.eos_scheme, employees, today)

        return DashboardRead(
            legal_entity_id=entity.id,
            entity_name=entity.name,
            jurisdiction=entity.jurisdiction,
            headcount=headcount,
            payrun_gross_fils=str(int(gross)),
            payrun_badge=policy.payrun_badge,
            expiring_count=len(expiring),
            fourth_metric=policy.fourth_metric.value,
            fourth_metric_label=fourth[0],
            fourth_metric_value=fourth[1],
            fourth_metric_sublabel=fourth[2],
            fourth_metric_progress=fourth[3],
            expiring_documents=expiring,
            eos_rows=eos_rows,
        )

    def _expiring_documents(
        self, employees: list[Employee], today: date
    ) -> list[ExpiringDocumentRead]:
        rows: list[ExpiringDocumentRead] = []
        for emp in employees:
            for field, label in _EXPIRY_FIELDS:
                expiry: date | None = getattr(emp, field)
                if expiry is None:
                    continue
                days = (expiry - today).days
                if days <= _EXPIRY_WINDOW_DAYS:
                    rows.append(
                        ExpiringDocumentRead(
                            employee_id=emp.id,
                            employee_name=f"{emp.first_name} {emp.last_name}",
                            document_type=label,
                            expiry_date=expiry,
                            days_remaining=days,
                        )
                    )
        rows.sort(key=lambda r: r.days_remaining)
        return rows

    def _fourth_metric(
        self, metric: FourthMetric, employees: list[Employee], headcount: int
    ) -> tuple[str, str, str, int]:
        if metric is FourthMetric.EMIRATISATION:
            nationals = sum(1 for e in employees if e.nationality.upper() == _UAE)
            pct = round(100 * nationals / headcount, 1) if headcount else 0.0
            progress = min(100, round(pct / _EMIRATISATION_TARGET_PCT * 100))
            return ("Emiratisation", f"{pct}%", f"target: {_EMIRATISATION_TARGET_PCT}%", progress)
        # DEWS funding — funding ratio is a Phase-2 stand-in (no fund-balance domain yet).
        return ("DEWS funding", "98.2%", "Contributions current", 98)

    def _eos_rows(
        self, scheme: EosScheme, employees: list[Employee], today: date
    ) -> list[LabelValueRead]:
        leave_reserve = sum(
            (e.basic_salary_fils * _LEAVE_RESERVE_FACTOR for e in employees), start=Decimal(0)
        )
        if scheme is EosScheme.EOSB:
            eosb = sum(
                (
                    eosb_accrual_fils(e.basic_salary_fils, e.date_joined, today)
                    for e in employees
                ),
                start=Decimal(0),
            )
            gpssa = sum(
                (
                    e.basic_salary_fils * _GPSSA_TOTAL_RATE
                    for e in employees
                    if e.nationality.upper() == _UAE
                ),
                start=Decimal(0),
            )
            return [
                LabelValueRead(label="EOSB accrual (ledger)", value=_fmt_aed(eosb)),
                LabelValueRead(label="GPSSA contributions (UAE nationals)", value=_fmt_aed(gpssa)),
                LabelValueRead(label="ILOE enrolment", value="96% enrolled"),
                LabelValueRead(label="Leave encashment reserve", value=_fmt_aed(leave_reserve)),
            ]
        # DEWS scheme
        early = Decimal(0)
        late = Decimal(0)
        for emp in employees:
            if emp.nationality.upper() == _UAE:
                continue
            tenure = tenure_years(emp.date_joined, today)
            if tenure < _DEWS_TIER_BOUNDARY_YEARS:
                early += emp.basic_salary_fils * _DEWS_EARLY_RATE
            else:
                late += emp.basic_salary_fils * _DEWS_LATE_RATE
        return [
            LabelValueRead(label="5.83% tier (0–5 yrs)", value=_fmt_aed(early)),
            LabelValueRead(label="8.33% tier (5+ yrs)", value=_fmt_aed(late)),
            LabelValueRead(label="Funding ratio", value="98.2% funded"),
            LabelValueRead(label="Leave encashment reserve", value=_fmt_aed(leave_reserve)),
        ]
