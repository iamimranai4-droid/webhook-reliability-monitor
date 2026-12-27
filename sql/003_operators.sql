CREATE TABLE IF NOT EXISTS operators (
    username   text PRIMARY KEY CHECK (username <> ''),
    key_hash   text NOT NULL UNIQUE,
    role       text NOT NULL CHECK (role IN ('viewer', 'operator')),
    created_at timestamptz NOT NULL DEFAULT now()
);