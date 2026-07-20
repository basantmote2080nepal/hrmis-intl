from pydantic import BaseModel

from app.models.legal_entity import Jurisdiction
from app.services.jurisdiction import EmployeeBenefit, JurisdictionPolicy


class JurisdictionPolicyRead(BaseModel):
    """The applicable-policies payload every jurisdiction-conditional screen reads
    from (design_README §"applicable policies") — no per-component branching."""

    jurisdiction: Jurisdiction
    pay_channel: str
    payrun_badge: str
    fourth_metric: str
    eos_scheme: str
    wizard_generate_label: str

    @classmethod
    def from_policy(cls, policy: JurisdictionPolicy) -> "JurisdictionPolicyRead":
        return cls(
            jurisdiction=policy.jurisdiction,
            pay_channel=policy.pay_channel.value,
            payrun_badge=policy.payrun_badge,
            fourth_metric=policy.fourth_metric.value,
            eos_scheme=policy.eos_scheme.value,
            wizard_generate_label=policy.wizard_generate_label,
        )


class EmployeeBenefitRead(BaseModel):
    kind: str
    title: str
    employee_rate: str
    employer_rate: str

    @classmethod
    def from_benefit(cls, benefit: EmployeeBenefit) -> "EmployeeBenefitRead":
        return cls(
            kind=benefit.kind.value,
            title=benefit.title,
            employee_rate=benefit.employee_rate,
            employer_rate=benefit.employer_rate,
        )
