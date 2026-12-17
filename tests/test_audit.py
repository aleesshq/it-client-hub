import pytest

pytestmark = pytest.mark.anyio
CLIENT = {"name": "Маяк", "contact_person": "Ирина", "contact_details": "101"}


@pytest.mark.parametrize("headers", [
    {"Origin": "http://localhost:9001"}, {"Origin": "null"}, {"Host": "example.invalid"},
])
async def test_local_writes_only(api, headers):
    response = await api.post("/api/clients", headers=headers, json=CLIENT)
    assert response.status_code == 403
    assert (await api.get("/api/clients")).json() == []


async def test_empty_submission_from_other_origin(api):
    response = await api.post("/api/requests/1/submit", headers={"Origin": "http://example.invalid"})
    assert response.status_code == 403


async def test_local_origin_and_literal_text(api):
    data = {**CLIENT, "name": 'Клуб "А & Б" <текст>'}
    response = await api.post("/api/clients", headers={"Origin": "http://127.0.0.1"}, json=data)
    assert response.status_code == 201
    assert (await api.get("/api/clients/1")).json()["name"] == data["name"]


async def test_null_character_rejected(api):
    response = await api.post("/api/clients", json={**CLIENT, "name": "Клуб\0"})
    assert response.status_code == 422
    assert (await api.get("/api/clients")).json() == []


@pytest.mark.parametrize("path,data", [
    ("clients", CLIENT),
    ("requests", dict(client_id=1, subject="Сеть", description="Монтаж", opened_on="2026-01-01")),
    ("requests/1/interactions", dict(kind="email", comment="Сроки", occurred_on="2026-01-02")),
    ("requests/1/offer", dict(solution="Монтаж", terms="Неделя", price_kopecks="1")),
    ("requests/1/decision", dict(status="accepted", decision_comment="Да")),
    ("requests/1/contract", dict(client_id=1, offer_id=1, number="Д", signed_on="2026-01-03",
                                 amount_kopecks="1")),
    ("requests/1/close", dict(occurred_on="2026-01-02", comment="Отмена")),
])
async def test_each_field_is_required(api, path, data):
    for field in data:
        for bad in ({k: v for k, v in data.items() if k != field}, {**data, field: "  "}):
            response = await api.post("/api/" + path, json=bad)
            assert response.status_code == 422
            assert response.json()["field"] == field
    assert (await api.get("/api/overview")).json()["client_count"] == 0
