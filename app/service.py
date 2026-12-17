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
    history = db.execute(
        "SELECT * FROM interactions WHERE request_id=? ORDER BY occurred_on, id",
        (request_id,),
    ).fetchall()
    offer = db.execute("SELECT * FROM offers WHERE request_id=?", (request_id,)).fetchone()
    contract = None
    if offer:
        offer = {**offer, "price_kopecks": str(offer["price_kopecks"])}
        contract = db.execute("SELECT * FROM contracts WHERE offer_id=?", (offer["id"],)).fetchone()
        if contract:
            contract = {**contract, "amount_kopecks": str(contract["amount_kopecks"])}
    return {**row, "client": client(db, row["client_id"]), "interactions": list(map(dict, history)),
            "offer": offer, "contract": contract}


def register_request(db, fields):
    client(db, fields["client_id"])
    request_id = db.execute(
        "INSERT INTO requests(client_id, subject, description, opened_on) "
        "VALUES(:client_id, :subject, :description, :opened_on)", fields
    ).lastrowid
    return request_card(db, request_id)


class Conflict(Exception):
    """Действие несовместимо с текущим состоянием обращения."""


def require_stage(card, *allowed):
    if card["stage"] not in allowed:
        raise Conflict("На этом этапе действие недоступно. Обновите карточку.")


def add_contact(db, card, fields):
    require_stage(card, "new", "clarifying", "proposed", "negotiating")
    db.execute(
        "INSERT INTO interactions(request_id, occurred_on, kind, comment) "
        "VALUES(:request_id, :occurred_on, :kind, :comment)",
        {**fields, "request_id": card["id"]},
    )
    return "clarifying" if card["stage"] == "new" else card["stage"]


def close(db, card, fields):
    require_stage(card, "new", "clarifying", "proposed")
    add_contact(db, card, {**fields, "kind": "closure"})
    db.execute("UPDATE offers SET status='withdrawn' WHERE request_id=? AND status='draft'",
               (card["id"],))
    return "closed"


def prepare_offer(db, card, fields):
    require_stage(card, "clarifying")
    db.execute(
        "INSERT INTO offers(request_id, solution, price_kopecks, terms) VALUES(?, ?, ?, ?)",
        (card["id"], fields["solution"], int(fields["price_kopecks"]), fields["terms"]),
    )
    return "proposed"


def submit_offer(db, card, fields):
    require_stage(card, "proposed")
    changed = db.execute("UPDATE offers SET status='pending' WHERE request_id=? AND status='draft'",
                         (card["id"],))
    if not changed.rowcount:
        raise Conflict("Нет черновика для передачи")
    return "negotiating"


def decide(db, card, fields):
    require_stage(card, "negotiating")
    changed = db.execute(
        "UPDATE offers SET status=?, decision_comment=? WHERE request_id=? AND status='pending'",
        (fields["status"], fields["decision_comment"], card["id"]),
    )
    if not changed.rowcount:
        raise Conflict("Нет предложения, ожидающего решения")
    return "negotiating" if fields["status"] == "accepted" else "closed"


def sign(db, card, fields):
    require_stage(card, "negotiating")
    offer = card["offer"]
    if not offer or offer["status"] != "accepted":
        raise Conflict("Сначала нужно принять предложение")
    if fields["client_id"] != card["client_id"]:
        client(db, fields["client_id"])
        raise Conflict("Клиент не соответствует обращению")
    if fields["offer_id"] != offer["id"]:
        if not db.execute("SELECT 1 FROM offers WHERE id=?", (fields["offer_id"],)).fetchone():
            raise MissingRecord("Предложение не найдено")
        raise Conflict("Предложение относится к другому обращению")
    if db.execute("SELECT 1 FROM contracts WHERE number=?", (fields["number"],)).fetchone():
        raise Conflict("Договор с таким номером уже зарегистрирован")
    db.execute(
        "INSERT INTO contracts(offer_id, number, signed_on, amount_kopecks) VALUES(?, ?, ?, ?)",
        (offer["id"], fields["number"], fields["signed_on"], int(fields["amount_kopecks"])),
    )
    return "won"


def apply_action(db, request_id, action, fields):
    """Перечитать состояние под блокировкой записи, сохранить действие и этап вместе."""
    card = request_card(db, request_id)
    stage = action(db, card, fields)
    if stage != card["stage"]:
        db.execute("UPDATE requests SET stage=? WHERE id=?", (stage, request_id))
    return request_card(db, request_id)


def overview(db):
    """Сводка и договоры из одного снимка базы без дублирования по контактам."""
    stages = dict.fromkeys(("new", "clarifying", "proposed", "negotiating", "won", "closed"), 0)
    stages.update(db.execute("SELECT stage, COUNT(*) FROM requests GROUP BY stage"))
    rows = db.execute("""
        SELECT d.number, d.signed_on, d.amount_kopecks, r.id AS request_id,
               r.subject, c.name AS client_name
        FROM contracts d
        JOIN offers o ON o.id = d.offer_id
        JOIN requests r ON r.id = o.request_id
        JOIN clients c ON c.id = r.client_id
        ORDER BY d.signed_on DESC, d.id DESC
    """)
    contracts = [{**row, "amount_kopecks": str(row["amount_kopecks"])} for row in rows]
    return {
        "client_count": db.execute("SELECT COUNT(*) FROM clients").fetchone()[0],
        "request_count": sum(stages.values()),
        "contract_count": len(contracts),
        "stages": stages,
        "contracts": contracts,
    }
