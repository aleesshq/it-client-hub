"""Локальный HTTP-интерфейс учебной CRM."""

import sqlite3
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

from fastapi import FastAPI, Path as PathParam
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, field_validator

from . import service
from .db import APP_DIR, DATABASE, connection, initialize

MAX_ID = 2**63 - 1
RecordId = Annotated[int, PathParam(gt=0, le=MAX_ID)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_min_length=1)

    @field_validator("*")
    @classmethod
    def reject_null_character(cls, value):
        if isinstance(value, str) and "\x00" in value:
            raise ValueError("Недопустимый символ")
        return value


class ClientInput(Input):
    name: str
    contact_person: str
    contact_details: str


def calendar_date(value):
    if not isinstance(value, str) or len(value) != 10 or value[4:5] != "-":
        raise ValueError("Ожидается дата ГГГГ-ММ-ДД")
    return value


def check_amount(value: str):
    if not value.isascii() or not value.isdecimal() or len(value) > 19 or int(value) > MAX_ID:
        raise ValueError("Ожидается целое число копеек")
    return value


Day = Annotated[date, BeforeValidator(calendar_date)]
Kopecks = Annotated[str, AfterValidator(check_amount)]
LinkId = Annotated[int, Field(strict=True, gt=0, le=MAX_ID)]
Stage = Literal["new", "clarifying", "proposed", "negotiating", "won", "closed"]


class RequestInput(Input):
    client_id: LinkId
    subject: str
    description: str
    opened_on: Day


class Closure(Input):
    occurred_on: Day
    comment: str


class Interaction(Closure):
    kind: Literal["call", "email", "meeting"]


class Offer(Input):
    solution: str
    price_kopecks: Kopecks
    terms: str


class Decision(Input):
    status: Literal["accepted", "rejected"]
    decision_comment: str


class Contract(Input):
    client_id: LinkId
    offer_id: LinkId
    number: str
    signed_on: Day
    amount_kopecks: Kopecks


def create_app(database: Path = DATABASE):
    @asynccontextmanager
    async def lifespan(_):
        initialize(database)
        yield

    api = FastAPI(title="IT Client Hub", version="0.1", lifespan=lifespan)

    @api.middleware("http")
    async def local_access(request, call_next):
        host = request.headers.get("host", "")
        origin = request.headers.get("origin")
        local = host.split(":", 1)[0].lower() in {"127.0.0.1", "localhost"}
        if not local or (origin is not None and origin != "http://" + host):
            return JSONResponse({"code": "forbidden", "message": "Недопустимый адрес запроса"}, 403)
        response = await call_next(request)
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @api.exception_handler(RequestValidationError)
    async def invalid(_, exc):
        issue = exc.errors()[0]
        field = str(issue["loc"][-1])
        message = {
            "occurred_on": "Укажите существующую дату",
            "signed_on": "Укажите существующую дату",
            "price_kopecks": "Проверьте цену предложения",
            "amount_kopecks": "Проверьте сумму договора",
            "opened_on": "Укажите существующую дату",
            "client_id": "Выберите клиента",
            "stage": "Недопустимый этап",
        }.get(field, "Проверьте значение поля")
        if issue["type"] == "extra_forbidden":
            message = "Это поле нельзя передавать"
        return JSONResponse({"code": "invalid", "message": message, "field": field}, 422)

    @api.exception_handler(service.MissingRecord)
    async def missing(_, exc):
        return JSONResponse({"code": "not_found", "message": str(exc)}, 404)

    @api.exception_handler(service.Conflict)
    async def conflict(_, exc):
        return JSONResponse({"code": "conflict", "message": str(exc)}, 409)

    @api.exception_handler(sqlite3.Error)
    async def storage_error(_, exc):
        return JSONResponse({"code": "storage", "message": "Ошибка хранилища данных"}, 500)

    @api.get("/api/overview")
    def overview():
        with connection(database) as db:
            return service.overview(db)

    @api.get("/api/clients")
    def clients():
        with connection(database) as db:
            return service.clients(db)

    @api.get("/api/clients/{client_id}")
    def client(client_id: RecordId):
        with connection(database) as db:
            return service.client_card(db, client_id)

    @api.post("/api/clients", status_code=201)
    def create_client(data: ClientInput):
        with connection(database, write=True) as db:
            return service.save_client(db, data.model_dump())

    @api.put("/api/clients/{client_id}")
    def update_client(client_id: RecordId, data: ClientInput):
        with connection(database, write=True) as db:
            return service.save_client(db, data.model_dump(), client_id)

    @api.get("/api/requests")
    def requests(q: str = "", stage: Stage | None = None):
        with connection(database) as db:
            return service.requests(db, q, stage)

    @api.post("/api/requests", status_code=201)
    def register(data: RequestInput):
        with connection(database, write=True) as db:
            return service.register_request(db, data.model_dump(mode="json"))

    @api.get("/api/requests/{request_id}")
    def request(request_id: RecordId):
        with connection(database) as db:
            return service.request_card(db, request_id)

    def change(request_id, action, data):
        with connection(database, write=True) as db:
            return service.apply_action(db, request_id, action, data.model_dump(mode="json"))

    @api.post("/api/requests/{request_id}/interactions", status_code=201)
    def add_contact(request_id: RecordId, data: Interaction):
        return change(request_id, service.add_contact, data)

    @api.post("/api/requests/{request_id}/close")
    def close(request_id: RecordId, data: Closure):
        return change(request_id, service.close, data)

    @api.post("/api/requests/{request_id}/offer", status_code=201)
    def prepare_offer(request_id: RecordId, data: Offer):
        return change(request_id, service.prepare_offer, data)

    @api.post("/api/requests/{request_id}/submit")
    def submit(request_id: RecordId, data: Input | None = None):
        return change(request_id, service.submit_offer, data or Input())

    @api.post("/api/requests/{request_id}/decision")
    def decide(request_id: RecordId, data: Decision):
        return change(request_id, service.decide, data)

    @api.post("/api/requests/{request_id}/contract", status_code=201)
    def register_contract(request_id: RecordId, data: Contract):
        return change(request_id, service.sign, data)

    api.mount("/", StaticFiles(directory=APP_DIR / "static", html=True), name="static")
    return api


app = create_app()
