"""The Jurisdiction Rule Engine — one pure resolver every jurisdiction-conditional
rule flows through (dashboard API + benefit card), so no screen branches per
jurisdiction (design_README §"applicable policies"). No I/O; exhaustively unit-tested.

Money is fils (Decimal). UAE end-of-service rules:
- mainland / free zone → EOSB gratuity (21 days/yr for the first 5 years, 30/yr after)
- DIFC / ADGM → DEWS funded savings (5.83% of wage <5 yrs, 8.33% ≥5 yrs)
- UAE nationals ('AE') → GPSSA pension (employee 5% / employer 12.5%) regardless
"""

from dataclasses import dataclass
from datetime import date
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum

from app.models.legal_entity import Jurisdiction

_DAYS_PER_YEAR = Decimal(365)
_EOSB_FIRST_TIER_DAYS = Decimal(21)
_EOSB_SECOND_TIER_DAYS = Decimal(30)
_EOSB_TIER_BOUNDARY_YEARS = Decimal(5)
_MONTHS_PER_YEAR = Decimal(12)

_UAE_NATIONAL = "AE"
_DEWS_JURISDICTIONS = frozenset({Jurisdiction.DIFC, Jurisdiction.ADGM})


class PayChannel(StrEnum):
    WPS_SIF = "wps_sif"
    BANK_TRANSFER = "bank_transfer"


class FourthMetric(StrEnum):
    EMIRATISATION = "emiratisation"
    DEWS_FUNDING = "dews_funding"


class EosScheme(StrEnum):
    EOSB = "eosb"
    DEWS = "dews"


class BenefitKind(StrEnum):
    GPSSA = "gpssa"
    DEWS = "dews"
    EOSB = "eosb"


@dataclass(frozen=True)
class JurisdictionPolicy:
    jurisdiction: Jurisdiction
    pay_channel: PayChannel
    payrun_badge: str
    fourth_metric: FourthMetric
    eos_scheme: EosScheme
    wizard_generate_label: str


@dataclass(frozen=True)
class EmployeeBenefit:
    kind: BenefitKind
    title: str
    # Contribution percentages as strings for display (e.g. "5.83"); empty where N/A.
    employee_rate: str
    employer_rate: str


def resolve_entity_policies(jurisdiction: Jurisdiction) -> JurisdictionPolicy:
    """The jurisdiction-driven shape of the dashboard + pay-run wizard."""
    if jurisdiction in _DEWS_JURISDICTIONS:
        return JurisdictionPolicy(
            jurisdiction=jurisdiction,
            pay_channel=PayChannel.BANK_TRANSFER,
            payrun_badge="Bank transfer",
            fourth_metric=FourthMetric.DEWS_FUNDING,
            eos_scheme=EosScheme.DEWS,
            wizard_generate_label="Generate bank transfer file",
        )
    # mainland_mohre and freezone
    return JurisdictionPolicy(
        jurisdiction=jurisdiction,
        pay_channel=PayChannel.WPS_SIF,
        payrun_badge="SIF ready",
        fourth_metric=FourthMetric.EMIRATISATION,
        eos_scheme=EosScheme.EOSB,
        wizard_generate_label="Generate SIF (WPS file)",
    )


def _tenure_years(date_joined: date, as_of: date) -> Decimal:
    return Decimal((as_of - date_joined).days) / _DAYS_PER_YEAR


def resolve_employee_benefit(
    jurisdiction: Jurisdiction, nationality: str, tenure_years: Decimal
) -> EmployeeBenefit:
    """The end-of-service / pension benefit an employee accrues.

    UAE nationals always get GPSSA; otherwise DIFC/ADGM get DEWS and the rest EOSB.
    """
    if nationality.upper() == _UAE_NATIONAL:
        return EmployeeBenefit(
            kind=BenefitKind.GPSSA,
            title="GPSSA pension",
            employee_rate="5",
            employer_rate="12.5",
        )
    if jurisdiction in _DEWS_JURISDICTIONS:
        rate = "5.83" if tenure_years < _EOSB_TIER_BOUNDARY_YEARS else "8.33"
        return EmployeeBenefit(
            kind=BenefitKind.DEWS,
            title="DEWS savings plan",
            employee_rate="",
            employer_rate=rate,
        )
    return EmployeeBenefit(
        kind=BenefitKind.EOSB,
        title="EOSB accrual",
        employee_rate="",
        employer_rate="",
    )


def eosb_accrual_fils(basic_salary_fils: Decimal, date_joined: date, as_of: date) -> Decimal:
    """Statutory gratuity accrued to `as_of`, in fils (rounded to whole fils).

    Daily wage = monthly basic × 12 / 365. 21 days/yr for the first 5 years,
    30 days/yr thereafter. Returns 0 for a future join date.
    """
    tenure = _tenure_years(date_joined, as_of)
    if tenure <= 0:
        return Decimal(0)
    daily_wage = basic_salary_fils * _MONTHS_PER_YEAR / _DAYS_PER_YEAR
    if tenure <= _EOSB_TIER_BOUNDARY_YEARS:
        days = _EOSB_FIRST_TIER_DAYS * tenure
    else:
        first = _EOSB_FIRST_TIER_DAYS * _EOSB_TIER_BOUNDARY_YEARS
        second = _EOSB_SECOND_TIER_DAYS * (tenure - _EOSB_TIER_BOUNDARY_YEARS)
        days = first + second
    return (daily_wage * days).quantize(Decimal(1), rounding=ROUND_HALF_UP)


def tenure_years(date_joined: date, as_of: date) -> Decimal:
    """Public wrapper for callers that need tenure alongside a benefit."""
    return _tenure_years(date_joined, as_of)
