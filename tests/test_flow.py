import pytest

pytestmark = pytest.mark.anyio
CLIENT = {"name": "Синий маяк", "contact_person": "Ирина", "contact_details": "101"}
REQUEST = {"subject": "Сеть", "description": "Настроить Wi-Fi", "opened_on": "2026-12-17"}


async def test_clients_and_requests(open_api):
    async with open_api() as api:
        assert (await api.get("/api/clients")).json() == []
        for name in ("Синий маяк", "Маяк-2"):
            created = await api.post("/api/clients", json={**CLIENT, "name": f" {name} "})
            assert created.status_code == 201
            assert created.json()["name"] == name
            data = {**REQUEST, "client_id": created.json()["id"]}
            result = await api.post("/api/requests", json=data)
            assert result.status_code == 201
            assert result.json()["stage"] == "new"
        saved = await api.put("/api/clients/1", json={**CLIENT, "contact_details": "102"})
        assert saved.status_code == 200
    async with open_api() as api:
        clients = (await api.get("/api/clients")).json()
        assert [c["id"] for c in clients] == [2, 1]
        card = (await api.get("/api/clients/1")).json()
        assert [r["id"] for r in card["requests"]] == [1]
        record = (await api.get("/api/requests/1")).json()
        assert record["client"]["contact_details"] == "102"
        assert record["opened_on"] == REQUEST["opened_on"]
        rows = (await api.get("/api/requests")).json()
        assert [r["id"] for r in rows] == [2, 1]
        filtered = await api.get("/api/requests", params={"q": "СИНИЙ", "stage": "new"})
        assert [r["id"] for r in filtered.json()] == [1]
        assert (await api.get("/api/requests", params={"q": "%"})).json() == []


async def test_web_interface(api):
    assert 'lang="ru"' in (await api.get("/")).text
    for url in ("/app.js", "/styles.css", "/empty.svg", "/mark.svg"):
        assert (await api.get(url)).status_code == 200
    assert (await api.get("/data/hub.sqlite3")).status_code == 404
