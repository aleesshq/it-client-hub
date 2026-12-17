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
