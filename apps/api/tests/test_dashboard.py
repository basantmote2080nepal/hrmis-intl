"""Dashboard reshapes entirely from the jurisdiction resolver — one payload shape,
different content for mainland vs DIFC."""

from datetime import UTC, datetime, timedelta

from httpx import AsyncClient

from app.models.user import UserRole
from tests._hrmis import create_company, create_employee, create_entity, login, promote


def _in_days(days: int) -> str:
    return (datetime.now(UTC).date() + timedelta(days=days)).isoformat()


async def test_mainland_dashboard_shape(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    company_id = await create_company(client, auth)
    entity_id = await create_entity(
        client, auth, company_id, name="Acme Trading LLC", jurisdiction="mainland_mohre"
    )
    await create_employee(client, auth, entity_id, employee_no="E-1", nationality="AE")
    await create_employee(
        client, auth, entity_id, employee_no="E-2", nationality="IN", visa_expiry_date=_in_days(10)
    )

    dash = await client.get(f"/api/v1/legal-entities/{entity_id}/dashboard", headers=auth)
    assert dash.status_code == 200
    body = dash.json()
    assert body["headcount"] == 2
    assert body["payrun_badge"] == "SIF ready"
    assert body["fourth_metric"] == "emiratisation"
    assert body["fourth_metric_label"] == "Emiratisation"
    eos_labels = [row["label"] for row in body["eos_rows"]]
    assert "EOSB accrual (ledger)" in eos_labels
    # The near-expiry visa shows up in the expiring list with its days remaining.
    assert body["expiring_count"] == 1
    assert body["expiring_documents"][0]["document_type"] == "visa"
    assert body["expiring_documents"][0]["days_remaining"] == 10


async def test_difc_dashboard_reshapes(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    company_id = await create_company(client, auth)
    entity_id = await create_entity(
        client, auth, company_id, name="Acme Capital DIFC", jurisdiction="difc"
    )
    await create_employee(client, auth, entity_id, employee_no="D-1", nationality="IN")

    body = (
        await client.get(f"/api/v1/legal-entities/{entity_id}/dashboard", headers=auth)
    ).json()
    assert body["payrun_badge"] == "Bank transfer"
    assert body["fourth_metric"] == "dews_funding"
    assert body["fourth_metric_label"] == "DEWS funding"
    eos_labels = [row["label"] for row in body["eos_rows"]]
    assert "5.83% tier (0–5 yrs)" in eos_labels
    assert "EOSB accrual (ledger)" not in eos_labels
