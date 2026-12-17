CREATE TABLE IF NOT EXISTS clients (
    id INTEGER PRIMARY KEY,
    name TEXT NOT NULL CHECK (trim(name) <> ''),
    contact_person TEXT NOT NULL CHECK (trim(contact_person) <> ''),
    contact_details TEXT NOT NULL CHECK (trim(contact_details) <> '')
);

CREATE TABLE IF NOT EXISTS requests (
    id INTEGER PRIMARY KEY,
    client_id INTEGER NOT NULL REFERENCES clients(id) ON DELETE RESTRICT,
    subject TEXT NOT NULL CHECK (trim(subject) <> ''),
    description TEXT NOT NULL CHECK (trim(description) <> ''),
    opened_on TEXT NOT NULL CHECK (date(opened_on) IS NOT NULL AND date(opened_on) = opened_on),
    stage TEXT NOT NULL DEFAULT 'new' CHECK (stage IN ('new', 'clarifying', 'proposed', 'negotiating', 'won', 'closed'))
);

CREATE INDEX IF NOT EXISTS requests_client ON requests(client_id);

CREATE TABLE IF NOT EXISTS interactions (
    id INTEGER PRIMARY KEY,
    request_id INTEGER NOT NULL REFERENCES requests(id) ON DELETE RESTRICT,
    occurred_on TEXT NOT NULL CHECK (date(occurred_on) IS NOT NULL AND date(occurred_on) = occurred_on),
    kind TEXT NOT NULL CHECK (kind IN ('call', 'email', 'meeting', 'closure')),
    comment TEXT NOT NULL CHECK (trim(comment) <> '')
);

CREATE INDEX IF NOT EXISTS history_order ON interactions(request_id, occurred_on, id);

CREATE TABLE IF NOT EXISTS offers (
    id INTEGER PRIMARY KEY,
    request_id INTEGER NOT NULL UNIQUE REFERENCES requests(id) ON DELETE RESTRICT,
    solution TEXT NOT NULL CHECK (trim(solution) <> ''),
    price_kopecks INTEGER NOT NULL CHECK (typeof(price_kopecks) = 'integer' AND price_kopecks >= 0),
    terms TEXT NOT NULL CHECK (trim(terms) <> ''),
    status TEXT NOT NULL DEFAULT 'draft' CHECK (status IN ('draft', 'pending', 'accepted', 'rejected', 'withdrawn')),
    decision_comment TEXT,
    CHECK (
        (status IN ('accepted', 'rejected') AND decision_comment IS NOT NULL AND trim(decision_comment) <> '')
        OR (status NOT IN ('accepted', 'rejected') AND decision_comment IS NULL)
    )
);

CREATE TABLE IF NOT EXISTS contracts (
    id INTEGER PRIMARY KEY,
    offer_id INTEGER NOT NULL UNIQUE REFERENCES offers(id) ON DELETE RESTRICT,
    number TEXT NOT NULL UNIQUE CHECK (number = trim(number) AND number <> ''),
    signed_on TEXT NOT NULL CHECK (date(signed_on) IS NOT NULL AND date(signed_on) = signed_on),
    amount_kopecks INTEGER NOT NULL CHECK (typeof(amount_kopecks) = 'integer' AND amount_kopecks >= 0)
);
