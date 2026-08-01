import pytest


@pytest.mark.anyio
async def test_create_user(admin_client):
    company = await admin_client.post("/companies", json={"code": "T", "name": "Test"})
    cid = company.json()["id"]
    response = await admin_client.post("/users", json={
        "email": "test@example.com", "name": "Test User", "company_id": cid,
    })
    assert response.status_code == 201
    data = response.json()
    assert data["email"] == "test@example.com"
    assert data["company_id"] == cid


@pytest.mark.anyio
async def test_list_users_filter_by_company(admin_client):
    c1 = (await admin_client.post("/companies", json={"code": "C1", "name": "C1"})).json()["id"]
    c2 = (await admin_client.post("/companies", json={"code": "C2", "name": "C2"})).json()["id"]
    await admin_client.post("/users", json={"email": "a@a.com", "name": "A", "company_id": c1})
    await admin_client.post("/users", json={"email": "b@b.com", "name": "B", "company_id": c2})

    all_users = await admin_client.get("/users")
    assert len(all_users.json()) == 2

    filtered = await admin_client.get(f"/users?company_id={c1}")
    assert len(filtered.json()) == 1
    assert filtered.json()[0]["email"] == "a@a.com"


@pytest.mark.anyio
async def test_get_user_not_found(admin_client):
    response = await admin_client.get("/users/9999")
    assert response.status_code == 404
