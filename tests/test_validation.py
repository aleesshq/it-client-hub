import pytest


@pytest.mark.parametrize("field", ["name", "contact_person", "contact_details"])
def test_invalid_client(api, field):
    data = {"name": "Маяк", "contact_person": "Ирина", "contact_details": "101"}
    api.post("/api/clients", json=data)
    invalid = {**data, field: "  "}
    assert api.post("/api/clients", json=invalid).status_code == 422
    assert api.put("/api/clients/1", json=invalid).status_code == 422
    assert api.get("/api/clients").json() == [{"id": 1, **data}]


@pytest.mark.parametrize("patch", [
    {"opened_on": "2026-02-29"}, {"opened_on": 0}, {"subject": " "},
    {"description": ""}, {"stage": "new"}, {"client_id": -1},
    {"client_id": True}, {"client_id": 2**63},
])
def test_invalid_request(api, patch):
    data = {"subject": "Связь", "description": "Монтаж", "opened_on": "2026-01-01", "client_id": 1}
    response = api.post("/api/requests", json={**data, **patch})
    assert response.status_code == 422
    assert response.json()["field"] in patch
    assert api.get("/api/requests").json() == []


def test_missing_records(api):
    data = {"subject": "Связь", "description": "Монтаж", "opened_on": "2026-01-01", "client_id": 42}
    assert api.post("/api/requests", json=data).status_code == 404
    assert api.get("/api/clients/42").status_code == 404
    assert api.get("/api/requests/42").status_code == 404
    assert api.get("/api/requests?stage=wrong").status_code == 422
    assert api.get("/api/requests").json() == []
