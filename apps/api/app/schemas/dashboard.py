import uuid
from datetime import date

from pydantic import BaseModel

from app.models.legal_entity import Jurisdiction


class ExpiringDocumentRead(BaseModel):
    employee_id: uuid.UUID
    employee_name: str
    # visa | emirates_id | labour_card | passport
    document_type: str
    expiry_date: date
    days_remaining: int


class LabelValueRead(BaseModel):
    label: str
    value: str


class DashboardRead(BaseModel):
    """Everything the dashboard renders, derived per jurisdiction from ONE resolver.

    The frontend renders exactly what this payload says (metric-4 label/value,
    badge, EOS panel rows) — no jurisdiction branches in components.
    """

    legal_entity_id: uuid.UUID
    entity_name: str
    jurisdiction: Jurisdiction
    headcount: int
    # fils, as a string (the money rule); the web formats it to "AED 842,500".
    payrun_gross_fils: str
    payrun_badge: str
    expiring_count: int
    # emiratisation | dews_funding — plus its display value and progress bar.
    fourth_metric: str
    fourth_metric_label: str
    fourth_metric_value: str
    fourth_metric_sublabel: str
    fourth_metric_progress: int
    expiring_documents: list[ExpiringDocumentRead]
    eos_rows: list[LabelValueRead]
