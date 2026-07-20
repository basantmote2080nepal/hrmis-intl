"""Document expiry engine.

`applicable_step` is pure and exhaustively testable. `ExpiryScanner.scan` walks a
tenant's live documents, and for each one that has just crossed a ladder threshold
claims a dispatch marker (unique key → idempotent) and raises an in-app
notification. Running the scan twice never double-notifies. See ADR-0002 §Celery.
"""

from datetime import date

from sqlalchemy.ext.asyncio import AsyncSession

from app.models.employee_document import DocumentType, EmployeeDocument
from app.models.notification import Notification
from app.repositories.employee import EmployeeRepository
from app.repositories.employee_document import EmployeeDocumentRepository
from app.repositories.notification import NotificationRepository
from app.tenancy import current_tenant_id

_CHANNEL = "in_app"
_CATEGORY = "document_expiry"
_EXPIRED_STEP = 0

_TYPE_LABEL = {
    DocumentType.PASSPORT: "Passport",
    DocumentType.VISA: "Visa",
    DocumentType.EMIRATES_ID: "Emirates ID",
    DocumentType.LABOUR_CARD: "Labour card",
    DocumentType.INSURANCE: "Insurance",
    DocumentType.CONTRACT: "Contract",
    DocumentType.CERTIFICATE: "Certificate",
    DocumentType.OTHER: "Document",
}


def applicable_step(days_remaining: int, ladder: list[int]) -> int | None:
    """The ladder step a document at `days_remaining` currently sits in.

    <= 0 → the expired step (0). Otherwise the tightest ladder threshold already
    crossed (smallest ladder day >= days_remaining). None if still further out
    than the widest threshold.
    """
    if days_remaining <= 0:
        return _EXPIRED_STEP
    crossed = [day for day in ladder if day >= days_remaining]
    return min(crossed) if crossed else None


class ExpiryScanner:
    def __init__(self, db: AsyncSession, ladder: list[int]) -> None:
        self._db = db
        self._ladder = ladder
        self._docs = EmployeeDocumentRepository(db)
        self._employees = EmployeeRepository(db)
        self._notifications = NotificationRepository(db)

    async def scan(self, as_of: date) -> int:
        """Evaluate the armed tenant's documents; returns notifications created."""
        tenant_id = current_tenant_id(self._db)
        created = 0
        for document in await self._docs.list_scannable():
            if document.expiry_date is None:
                continue
            days = (document.expiry_date - as_of).days
            step = applicable_step(days, self._ladder)
            if step is None:
                continue
            claimed = await self._notifications.try_claim_dispatch(
                tenant_id, document.id, step, _CHANNEL
            )
            if not claimed:
                continue
            self._notifications.add(await self._build_notification(document, days))
            created += 1
        if created:
            await self._db.commit()
        return created

    async def _build_notification(self, document: EmployeeDocument, days: int) -> Notification:
        employee = await self._employees.get_by_id(document.employee_id)
        who = f"{employee.first_name} {employee.last_name}" if employee else "Employee"
        label = _TYPE_LABEL[document.document_type]
        if days <= 0:
            title = f"{label} expired"
        else:
            title = f"{label} expiring in {days} day{'s' if days != 1 else ''}"
        detail = f"{who}"
        if document.document_number:
            detail += f" · {document.document_number}"
        return Notification(
            tenant_id=current_tenant_id(self._db),
            category=_CATEGORY,
            title=title,
            body=detail,
            employee_document_id=document.id,
        )
