import asyncio
from contextlib import closing
import sqlite3

import pytest

pytestmark = pytest.mark.anyio
CONTACT = {"kind": "call", "occurred_on": "2026-12-10", "comment": "Обсудили сроки"}
OFFER = {"solution": "Настроить сеть", "terms": "За неделю", "price_kopecks": "1234567"}
YES = {"status": "accepted", "decision_comment": "Условия подходят"}
NO = {"status": "rejected", "decision_comment": "Отказ от проекта"}
DEAL = {"client_id": 1, "offer_id": 1, "number": "Д-01",
        "signed_on": "2026-12-12", "amount_kopecks": "1234567"}


async def create(api, name="Синий маяк"):
    client = await api.post("/api/clients", json={
        "name": name, "contact_person": "Анна", "contact_details": "101",
    })
    response = await api.post("/api/requests", json={
        "client_id": client.json()["id"], "subject": "Сеть",
        "description": "Настройка сети", "opened_on": "2026-12-01",
    })
    assert response.status_code == 201 and response.json()["stage"] == "new"
    return "/api/requests/" + str(response.json()["id"])


async def act(api, path, action, data=None, code=200):
    response = await api.post(f"{path}/{action}", json=data)
    assert response.status_code == code, response.text
    return response.json()


async def pending(api, name="Синий маяк", price="1234567"):
    path = await create(api, name)
    card = await act(api, path, "interactions", CONTACT, 201)
    assert card["stage"] == "clarifying"
    card = await act(api, path, "offer", {**OFFER, "price_kopecks": price}, 201)
    assert card["stage"] == "proposed" and card["offer"]["status"] == "draft"
    card = await act(api, path, "submit")
    assert card["stage"] == "negotiating" and card["offer"]["status"] == "pending"
    return path


async def test_two_outcomes_and_restart(open_api, tmp_path):
    async with open_api() as api:
        first = await pending(api)
        second = await pending(api, "Тихий двор")
        await act(api, first, "interactions", {**CONTACT, "kind": "email", "occurred_on": "2026-12-08"}, 201)
        accepted = await act(api, first, "decision", YES)
        assert accepted["stage"] == "negotiating" and accepted["contract"] is None
        won = await act(api, first, "contract", DEAL, 201)
        assert won["stage"] == "won" and won["contract"]["amount_kopecks"] == "1234567"
        assert [i["kind"] for i in won["interactions"]] == ["email", "call"]
        overview = (await api.get("/api/overview")).json()
        assert overview["contract_count"] == overview["stages"]["won"] == 1
        assert overview["stages"]["negotiating"] == 1
        assert overview["request_count"] == 2
        closed = await act(api, second, "decision", NO)
        assert closed["stage"] == "closed" and closed["contract"] is None
        assert closed["offer"]["decision_comment"] == NO["decision_comment"]
        assert len(closed["interactions"]) == 1
        final = (await api.get("/api/overview")).json()
        assert final["stages"]["closed"] == final["stages"]["won"] == 1
        assert final["contracts"] == overview["contracts"]
        for path in (first, second):
            await act(api, path, "interactions", CONTACT, 409)
            await act(api, path, "contract", DEAL, 409)
            await act(api, path, "decision", YES, 409)
    async with open_api() as api:
        assert (await api.get("/api/overview")).json() == final
        assert (await api.get(first)).json() == won
        assert (await api.get(second)).json() == closed
        assert [r["id"] for r in (await api.get("/api/requests?stage=won")).json()] == [1]
        assert [r["id"] for r in (await api.get("/api/requests?stage=closed&q=ТИХИЙ")).json()] == [2]
    with closing(sqlite3.connect(tmp_path / "test.sqlite3")) as db:
        assert db.execute("PRAGMA integrity_check").fetchall() == [("ok",)]
        assert db.execute("PRAGMA foreign_key_check").fetchall() == []
        assert db.execute("SELECT amount_kopecks, typeof(amount_kopecks) FROM contracts").fetchall() == [
            (1234567, "integer")
        ]


@pytest.mark.parametrize("stage", ["new", "clarifying", "proposed"])
async def test_early_closure(api, stage):
    path = await create(api)
    if stage != "new":
        await act(api, path, "interactions", CONTACT, 201)
    if stage == "proposed":
        await act(api, path, "offer", OFFER, 201)
    reason = {"occurred_on": "2026-12-11", "comment": "Потребность отпала"}
    await act(api, path, "close", {**reason, "comment": " "}, 422)
    card = await act(api, path, "close", reason)
    assert card["stage"] == "closed" and card["contract"] is None
    assert card["interactions"][-1]["kind"] == "closure"
    assert card["interactions"][-1]["comment"] == reason["comment"]
    if stage == "proposed":
        assert card["offer"]["status"] == "withdrawn"
    await act(api, path, "close", reason, 409)


async def test_no_skipped_or_repeated_steps(api):
    path = await create(api)
    await act(api, path, "offer", OFFER, 409)
    await act(api, path, "submit", code=409)
    await act(api, path, "decision", YES, 409)
    await act(api, path, "contract", DEAL, 409)
    for patch in ({"kind": "closure"}, {"occurred_on": "2026-04-31"}, {"comment": ""}):
        await act(api, path, "interactions", {**CONTACT, **patch}, 422)
    assert (await api.get(path)).json()["stage"] == "new"
    await act(api, path, "interactions", CONTACT, 201)
    await act(api, path, "offer", OFFER, 201)
    await act(api, path, "offer", OFFER, 409)
    await act(api, path, "decision", YES, 409)
    await act(api, path, "submit")
    await act(api, path, "submit", code=409)
    await act(api, path, "close", {"occurred_on": "2026-12-12", "comment": "Нет"}, 409)
    await act(api, path, "contract", DEAL, 409)
    await act(api, path, "decision", {**YES, "decision_comment": " "}, 422)
    await act(api, path, "decision", {**YES, "status": "pending"}, 422)
    accepted = await act(api, path, "decision", YES)
    await act(api, path, "decision", NO, 409)
    assert (await api.get(path)).json() == accepted


async def test_wrong_links_and_duplicate_number(api):
    first = await pending(api)
    second = await pending(api, "Тихий двор")
    await act(api, first, "decision", YES)
    await act(api, second, "decision", YES)
    for key in ("client_id", "offer_id"):
        await act(api, first, "contract", {**DEAL, key: 999}, 404)
        await act(api, first, "contract", {**DEAL, key: 2}, 409)
    await act(api, first, "contract", DEAL, 201)
    await act(api, second, "contract", {**DEAL, "client_id": 2, "offer_id": 2, "number": " Д-01 "}, 409)
    assert (await api.get(second)).json()["contract"] is None


@pytest.mark.parametrize("amount", ["0", "1", str(2**63 - 1)])
async def test_precise_amounts(api, amount):
    path = await pending(api, price=amount)
    await act(api, path, "decision", YES)
    card = await act(api, path, "contract", {**DEAL, "amount_kopecks": amount}, 201)
    assert card["contract"]["amount_kopecks"] == card["offer"]["price_kopecks"] == amount


@pytest.mark.parametrize("amount", ["-1", "1.5", "1e2", str(2**63), 100, True])
async def test_bad_amounts(api, amount):
    path = await pending(api)
    await act(api, path, "offer", {**OFFER, "price_kopecks": amount}, 422)
    before = await act(api, path, "decision", YES)
    await act(api, path, "contract", {**DEAL, "amount_kopecks": amount}, 422)
    assert (await api.get(path)).json() == before


async def test_failure_after_insert_rolls_back(api, tmp_path):
    path = await pending(api)
    before = await act(api, path, "decision", YES)
    with closing(sqlite3.connect(tmp_path / "test.sqlite3")) as db:
        db.execute("""CREATE TRIGGER simulate_error BEFORE UPDATE OF stage ON requests
                     WHEN NEW.stage='won' BEGIN SELECT RAISE(ABORT, 'сбой теста'); END""")
    error = await act(api, path, "contract", DEAL, 500)
    assert error["code"] == "storage"
    assert (await api.get(path)).json() == before


async def test_simultaneous_registration_creates_one_contract(api):

    path = await pending(api)
    await act(api, path, "decision", YES)
    replies = await asyncio.gather(
        api.post(path + "/contract", json=DEAL),
        api.post(path + "/contract", json={**DEAL, "number": "Д-02"}),
    )
    assert sorted(response.status_code for response in replies) == [201, 409]
    saved = next(response.json() for response in replies if response.status_code == 201)
    assert (await api.get(path)).json() == saved


async def test_contacts_preserve_stage_and_order(api):
    path = await create(api)
    await act(api, path, "interactions", CONTACT, 201)
    await act(api, path, "offer", OFFER, 201)
    before = await act(api, path, "interactions", {**CONTACT, "kind": "meeting"}, 201)
    assert before["stage"] == "proposed"
    await act(api, path, "submit")
    await act(api, path, "decision", YES)
    after = await act(api, path, "interactions", {**CONTACT, "kind": "email"}, 201)
    assert after["stage"] == "negotiating" and after["offer"]["status"] == "accepted"
    assert [row["kind"] for row in after["interactions"]] == ["call", "meeting", "email"]
    for change in ({"number": " "}, {"signed_on": "2026-02-29"}):
        await act(api, path, "contract", {**DEAL, **change}, 422)
    assert (await api.get(path)).json() == after


async def test_contract_uses_final_amount_without_changing_offer(api):
    path = await pending(api, price="9007199254740993")
    await act(api, path, "decision", YES)
    card = await act(api, path, "contract", {**DEAL, "amount_kopecks": "9007199254740994"}, 201)
    assert card["offer"]["price_kopecks"] == "9007199254740993"
    assert card["contract"]["amount_kopecks"] == "9007199254740994"
    overview = (await api.get("/api/overview")).json()
    assert overview["contracts"][0]["amount_kopecks"] == "9007199254740994"
