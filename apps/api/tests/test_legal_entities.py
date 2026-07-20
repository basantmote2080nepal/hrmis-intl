"""Legal entity domain: CRUD, the jurisdiction policies resolver endpoint."""

from httpx import AsyncClient

from app.models.user import UserRole
from tests._hrmis import create_company, create_entity, login, promote


async def test_legal_entity_crud_and_policies(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    company_id = await create_company(client, auth)

    entity_id = await create_entity(
        client, auth, company_id, name="Acme Trading LLC", jurisdiction="mainland_mohre"
    )

    got = await client.get(f"/api/v1/legal-entities/{entity_id}", headers=auth)
    assert got.status_code == 200
    assert got.json()["jurisdiction"] == "mainland_mohre"

    # Mainland → WPS/SIF + EOSB + emiratisation.
    policies = await client.get(f"/api/v1/legal-entities/{entity_id}/policies", headers=auth)
    assert policies.status_code == 200
    body = policies.json()
    assert body["pay_channel"] == "wps_sif"
    assert body["fourth_metric"] == "emiratisation"
    assert body["eos_scheme"] == "eosb"
    assert body["wizard_generate_label"] == "Generate SIF (WPS file)"


async def test_difc_entity_policies_reshape(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    company_id = await create_company(client, auth)
    entity_id = await create_entity(
        client, auth, company_id, name="Acme Capital DIFC", jurisdiction="difc"
    )

    policies = (
        await client.get(f"/api/v1/legal-entities/{entity_id}/policies", headers=auth)
    ).json()
    assert policies["pay_channel"] == "bank_transfer"
    assert policies["fourth_metric"] == "dews_funding"
    assert policies["eos_scheme"] == "dews"
    assert policies["wizard_generate_label"] == "Generate bank transfer file"


async def test_create_entity_unknown_company_404(
    client: AsyncClient, registered_user: dict[str, str]
) -> None:
    await promote(registered_user["email"], UserRole.HR_MANAGER)
    auth = await login(client, registered_user)
    import uuid

    resp = await client.post(
        "/api/v1/legal-entities",
        headers=auth,
        json={
            "company_id": str(uuid.uuid4()),
            "name": "Ghost",
            "jurisdiction": "difc",
        },
    )
    assert resp.status_code == 404
