"""Действия сотрудника в рамках одной транзакции."""


class MissingRecord(Exception):
    pass


def clients(db):
    rows = db.execute("SELECT * FROM clients")
    return sorted(map(dict, rows), key=lambda row: (row["name"].casefold(), row["id"]))


def client(db, client_id):
    row = db.execute("SELECT * FROM clients WHERE id = ?", (client_id,)).fetchone()
    if row is None:
        raise MissingRecord("Клиент не найден")
    return dict(row)


def client_card(db, client_id):
    result = client(db, client_id)
    rows = db.execute(
        "SELECT id, subject, opened_on, stage FROM requests "
        "WHERE client_id = ? ORDER BY opened_on DESC, id DESC", (client_id,)
    )
    return {**result, "requests": list(map(dict, rows))}


def save_client(db, fields, client_id=None):
    if client_id is None:
        client_id = db.execute(
            "INSERT INTO clients(name, contact_person, contact_details) "
            "VALUES(:name, :contact_person, :contact_details)", fields
        ).lastrowid
    else:
        db.execute(
            "UPDATE clients SET name=:name, contact_person=:contact_person, "
            "contact_details=:contact_details WHERE id=:id", {**fields, "id": client_id}
        )
    return client(db, client_id)


def requests(db, q, stage):
    rows = db.execute(
        "SELECT r.id, r.subject, r.opened_on, r.stage, r.client_id, c.name AS client_name "
        "FROM requests r JOIN clients c ON c.id=r.client_id "
        "WHERE (? IS NULL OR r.stage=?) ORDER BY r.opened_on DESC, r.id DESC",
        (stage, stage),
    )
    term = q.strip().casefold()
    return [dict(row) for row in rows if term in row["client_name"].casefold()]


def request_card(db, request_id):
    row = db.execute("SELECT * FROM requests WHERE id=?", (request_id,)).fetchone()
    if row is None:
        raise MissingRecord("Обращение не найдено")
    return {**row, "client": client(db, row["client_id"])}


def register_request(db, fields):
    client(db, fields["client_id"])
    request_id = db.execute(
        "INSERT INTO requests(client_id, subject, description, opened_on) "
        "VALUES(:client_id, :subject, :description, :opened_on)", fields
    ).lastrowid
    return request_card(db, request_id)
