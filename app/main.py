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
from pydantic import BaseModel, ConfigDict, Field, field_validator

from . import service
from .db import APP_DIR, DATABASE, connection, initialize

MAX_ID = 2**63 - 1
RecordId = Annotated[int, PathParam(gt=0, le=MAX_ID)]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True, str_min_length=1)


class ClientInput(Input):
    name: str
    contact_person: str
    contact_details: str


class RequestInput(Input):
    client_id: int = Field(strict=True, gt=0, le=MAX_ID)
    subject: str
    description: str
    opened_on: date

    @field_validator("opened_on", mode="before")
    @classmethod
    def calendar_date(cls, value):
        if not isinstance(value, str) or len(value) != 10 or value[4:5] != "-":
            raise ValueError("Ожидается дата ГГГГ-ММ-ДД")
        return value


def create_app(database: Path = DATABASE):
    @asynccontextmanager
    async def lifespan(_):
        initialize(database)
        yield

    api = FastAPI(title="IT Client Hub", version="0.1", lifespan=lifespan)

    @api.exception_handler(RequestValidationError)
    async def invalid(_, exc):
        issue = exc.errors()[0]
        field = str(issue["loc"][-1])
        message = {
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

    @api.exception_handler(sqlite3.Error)
    async def storage_error(_, exc):
        return JSONResponse({"code": "storage", "message": "Ошибка хранилища данных"}, 500)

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
    def requests(q: str = "", stage: Literal["new"] | None = None):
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

    api.mount("/", StaticFiles(directory=APP_DIR / "static", html=True), name="static")
    return api


app = create_app()
