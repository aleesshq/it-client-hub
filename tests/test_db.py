import sqlite3

import pytest

from app.db import connection, initialize


def test_reopen_and_rollback(tmp_path):
    path = tmp_path / "data" / "test.sqlite3"
    initialize(path)
    insert = "INSERT INTO clients(name, contact_person, contact_details) VALUES(?, ?, ?)"
    with connection(path, write=True) as db:
        db.execute(insert, ("Бюро", "Анна", "123"))
    initialize(path)
    with pytest.raises(sqlite3.IntegrityError), connection(path, write=True) as db:
        db.execute(insert, ("Второй", "Анна", "456"))
        db.execute("INSERT INTO requests(client_id,subject,description,opened_on)"
                   " VALUES(999,'А','Б','2026-01-01')")
    with connection(path) as db:
        assert db.execute("PRAGMA foreign_keys").fetchone()[0] == 1
        assert db.execute("SELECT COUNT(*) FROM clients").fetchone()[0] == 1
        assert db.execute("PRAGMA integrity_check").fetchone()[0] == "ok"
