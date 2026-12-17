import sqlite3

import pytest

from app import demo, service
from app.db import connection


@pytest.mark.anyio
async def test_empty_and_live_overview(api):
    async def read():
        result = await api.get("/api/overview")
        assert result.status_code == 200
        return result.json()

    empty = await read()
    assert len(empty["stages"]) == 6 and not any(empty["stages"].values())
    assert empty["client_count"] == empty["request_count"] == empty["contract_count"] == 0
    assert empty["contracts"] == []
    for name in ("Синий маяк", "Тихий двор"):
        client = (await api.post("/api/clients", json={
            "name": name, "contact_person": "Анна", "contact_details": "101",
        })).json()
        await api.post("/api/requests", json={
            "client_id": client["id"], "subject": "Сеть", "description": "Установка",
            "opened_on": "2026-12-01",
        })
    updated = await read()
    assert updated["client_count"] == updated["request_count"] == updated["stages"]["new"] == 2


@pytest.mark.anyio
async def test_demo_and_stage_totals(open_api, tmp_path):
    path = tmp_path / "test.sqlite3"
    assert demo.load_demo(path)
    assert not demo.load_demo(path)
    async with open_api() as api:
        summary = (await api.get("/api/overview")).json()
        assert summary["client_count"] == 3
        assert summary["request_count"] == 12
        assert summary["contract_count"] == len(summary["contracts"]) == 3
        assert summary["stages"] == {
            "new": 2, "clarifying": 2, "proposed": 1, "negotiating": 2, "won": 3, "closed": 2,
        }
        for stage, count in summary["stages"].items():
            assert len((await api.get("/api/requests", params={"stage": stage})).json()) == count
        for item in summary["contracts"]:
            card = (await api.get(f"/api/requests/{item['request_id']}")).json()
            assert card["contract"]["number"] == item["number"]
            assert card["client"]["name"] == item["client_name"]
        assert [c["amount_kopecks"] for c in summary["contracts"]] == ["12600000", "3675050", "8450000"]
        assert (await api.get("/api/overview")).json() == summary


@pytest.mark.anyio
async def test_never_mix_demo_with_existing_records(api, tmp_path):
    await api.post("/api/clients", json={"name": "Маяк", "contact_person": "Ира", "contact_details": "101"})
    before = (await api.get("/api/clients")).json()
    assert not demo.load_demo(tmp_path / "test.sqlite3")
    assert (await api.get("/api/clients")).json() == before
    assert not (await api.get("/api/requests")).json()


def test_demo_rollback(tmp_path, monkeypatch):
    path = tmp_path / "test.sqlite3"

    def fail(*args):
        raise RuntimeError("Тестовый сбой после создания клиентов")

    monkeypatch.setattr(demo, "add_case", fail)
    with pytest.raises(RuntimeError):
        demo.load_demo(path)
    with connection(path) as db:
        assert db.execute("SELECT COUNT(*) FROM clients").fetchone()[0] == 0


@pytest.mark.anyio
async def test_storage_error_is_safe_and_retry_works(api, monkeypatch):
    def fail(_):
        raise sqlite3.OperationalError("Внутренние сведения SQLite")

    with monkeypatch.context() as patch:
        patch.setattr(service, "overview", fail)
        response = await api.get("/api/overview")
        assert response.status_code == 500
        assert response.json() == {"code": "storage", "message": "Ошибка хранилища данных"}
    assert (await api.get("/api/overview")).status_code == 200
