"""Pure Jurisdiction Rule Engine tests — exhaustive, no I/O."""

from datetime import date
from decimal import Decimal

import pytest

from app.models.legal_entity import Jurisdiction
from app.services.jurisdiction import (
    BenefitKind,
    EosScheme,
    FourthMetric,
    PayChannel,
    eosb_accrual_fils,
    resolve_employee_benefit,
    resolve_entity_policies,
)

_WPS_JURISDICTIONS = [Jurisdiction.MAINLAND_MOHRE, Jurisdiction.FREEZONE]
_DEWS_JURISDICTIONS = [Jurisdiction.DIFC, Jurisdiction.ADGM]


@pytest.mark.parametrize("jurisdiction", _WPS_JURISDICTIONS)
def test_mainland_and_freezone_use_wps_and_eosb(jurisdiction: Jurisdiction) -> None:
    policy = resolve_entity_policies(jurisdiction)
    assert policy.pay_channel == PayChannel.WPS_SIF
    assert policy.payrun_badge == "SIF ready"
    assert policy.fourth_metric == FourthMetric.EMIRATISATION
    assert policy.eos_scheme == EosScheme.EOSB
    assert policy.wizard_generate_label == "Generate SIF (WPS file)"


@pytest.mark.parametrize("jurisdiction", _DEWS_JURISDICTIONS)
def test_difc_and_adgm_use_bank_transfer_and_dews(jurisdiction: Jurisdiction) -> None:
    policy = resolve_entity_policies(jurisdiction)
    assert policy.pay_channel == PayChannel.BANK_TRANSFER
    assert policy.payrun_badge == "Bank transfer"
    assert policy.fourth_metric == FourthMetric.DEWS_FUNDING
    assert policy.eos_scheme == EosScheme.DEWS
    assert policy.wizard_generate_label == "Generate bank transfer file"


@pytest.mark.parametrize("jurisdiction", list(Jurisdiction))
def test_uae_nationals_always_get_gpssa(jurisdiction: Jurisdiction) -> None:
    benefit = resolve_employee_benefit(jurisdiction, "AE", Decimal(3))
    assert benefit.kind == BenefitKind.GPSSA
    assert benefit.employee_rate == "5"
    assert benefit.employer_rate == "12.5"


@pytest.mark.parametrize("jurisdiction", _DEWS_JURISDICTIONS)
def test_non_national_in_dews_jurisdiction_gets_tiered_dews(jurisdiction: Jurisdiction) -> None:
    early = resolve_employee_benefit(jurisdiction, "IN", Decimal(2))
    assert early.kind == BenefitKind.DEWS
    assert early.employer_rate == "5.83"
    late = resolve_employee_benefit(jurisdiction, "IN", Decimal(7))
    assert late.employer_rate == "8.33"


@pytest.mark.parametrize("jurisdiction", _WPS_JURISDICTIONS)
def test_non_national_in_mainland_gets_eosb(jurisdiction: Jurisdiction) -> None:
    benefit = resolve_employee_benefit(jurisdiction, "PH", Decimal(3))
    assert benefit.kind == BenefitKind.EOSB


def test_eosb_zero_for_future_join_date() -> None:
    accrual = eosb_accrual_fils(Decimal(1000000), date(2027, 1, 1), date(2026, 1, 1))
    assert accrual == Decimal(0)


def test_eosb_first_five_years_uses_21_day_rate() -> None:
    # 10,000 AED basic = 1,000,000 fils; exactly 1 year of service.
    # daily = 1,000,000 * 12 / 365; accrual = daily * 21 * 1.
    accrual = eosb_accrual_fils(Decimal(1_000_000), date(2025, 1, 1), date(2026, 1, 1))
    expected = (Decimal(1_000_000) * Decimal(12) / Decimal(365) * Decimal(21)).quantize(Decimal(1))
    assert accrual == expected


def test_eosb_after_five_years_adds_30_day_rate() -> None:
    # 6 years: 21/yr for 5 years + 30/yr for the 6th.
    accrual = eosb_accrual_fils(Decimal(1_000_000), date(2020, 1, 1), date(2026, 1, 1))
    daily = Decimal(1_000_000) * Decimal(12) / Decimal(365)
    tenure = Decimal((date(2026, 1, 1) - date(2020, 1, 1)).days) / Decimal(365)
    days = Decimal(21) * Decimal(5) + Decimal(30) * (tenure - Decimal(5))
    expected = (daily * days).quantize(Decimal(1))
    assert accrual == expected
