import pytest


@pytest.mark.anyio
async def test_create_company(admin_client):
    response = await admin_client.post("/companies", json={"code": "ACME", "name": "Acme Corp"})
    assert response.status_code == 201
    data = response.json()
    assert data["code"] == "ACME"
    assert data["name"] == "Acme Corp"
    assert "id" in data


@pytest.mark.anyio
async def test_list_companies(admin_client):
    await admin_client.post("/companies", json={"code": "A", "name": "Company A"})
    await admin_client.post("/companies", json={"code": "B", "name": "Company B"})
    response = await admin_client.get("/companies")
    assert response.status_code == 200
    assert len(response.json()) == 2


@pytest.mark.anyio
async def test_get_company(admin_client):
    create = await admin_client.post("/companies", json={"code": "X", "name": "Company X"})
    company_id = create.json()["id"]
    response = await admin_client.get(f"/companies/{company_id}")
    assert response.status_code == 200
    assert response.json()["code"] == "X"


@pytest.mark.anyio
async def test_get_company_not_found(admin_client):
    response = await admin_client.get("/companies/9999")
    assert response.status_code == 404
