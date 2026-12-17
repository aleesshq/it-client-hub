"""Соединения и инициализация локальной базы."""

import sqlite3
from contextlib import closing, contextmanager
from pathlib import Path

APP_DIR = Path(__file__).resolve().parent
DATABASE = APP_DIR.parent / "data" / "hub.sqlite3"


def connect(path: Path):
    db = sqlite3.connect(path)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA foreign_keys = ON")
    return db


@contextmanager
def connection(path: Path, *, write=False):
    with closing(connect(path)) as db, db:
        db.execute("BEGIN IMMEDIATE" if write else "BEGIN")
        yield db


def initialize(path: Path):
    path.parent.mkdir(parents=True, exist_ok=True)
    schema = (APP_DIR / "schema.sql").read_text(encoding="utf-8")
    with closing(connect(path)) as db, db:
        db.executescript("BEGIN IMMEDIATE;\n" + schema)
