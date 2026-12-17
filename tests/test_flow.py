from fastapi.testclient import TestClient

from app.main import create_app

CLIENT = {"name": "Синий маяк", "contact_person": "Ирина", "contact_details": "101"}
REQUEST = {"subject": "Сеть", "description": "Настроить Wi-Fi", "opened_on": "2026-12-17"}


def test_clients_and_requests(tmp_path):
    path = tmp_path / "hub.sqlite3"
    with TestClient(create_app(path)) as api:
        assert api.get("/api/clients").json() == []
        for name in ("Синий маяк", "Маяк-2"):
            created = api.post("/api/clients", json={**CLIENT, "name": f" {name} "})
            assert created.status_code == 201
            assert created.json()["name"] == name
            result = api.post("/api/requests", json={**REQUEST, "client_id": created.json()["id"]})
            assert result.status_code == 201
            assert result.json()["stage"] == "new"
        assert api.put("/api/clients/1", json={**CLIENT, "contact_details": "102"}).status_code == 200
    with TestClient(create_app(path)) as api:
        assert [c["id"] for c in api.get("/api/clients").json()] == [2, 1]
        card = api.get("/api/clients/1").json()
        assert [r["id"] for r in card["requests"]] == [1]
        record = api.get("/api/requests/1").json()
        assert record["client"]["contact_details"] == "102"
        assert record["opened_on"] == REQUEST["opened_on"]
        assert [r["id"] for r in api.get("/api/requests").json()] == [2, 1]
        filtered = api.get("/api/requests", params={"q": "СИНИЙ", "stage": "new"})
        assert [r["id"] for r in filtered.json()] == [1]
        assert api.get("/api/requests", params={"q": "%"}).json() == []


def test_web_interface(api):
    assert 'lang="ru"' in api.get("/").text
    for url in ("/app.js", "/styles.css", "/empty.svg", "/mark.svg"):
        assert api.get(url).status_code == 200
    assert api.get("/data/hub.sqlite3").status_code == 404
