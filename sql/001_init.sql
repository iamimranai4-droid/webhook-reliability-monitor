BEGIN;

CREATE TABLE webhook_events (
    id                 uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source             text NOT NULL CHECK (source <> ''),
    event_id           text NOT NULL CHECK (event_id <> ''),
    event_type         text NOT NULL,
    payload            jsonb NOT NULL,
    payload_hash       text NOT NULL,
    status             text NOT NULL DEFAULT 'RECEIVED' CHECK (status IN
        ('RECEIVED','PROCESSING','RETRY_SCHEDULED','SUCCEEDED','DEAD_LETTER')),
    received_count     int NOT NULL DEFAULT 1 CHECK (received_count >= 1),
    conflict_count     int NOT NULL DEFAULT 0 CHECK (conflict_count >= 0),
    attempts           int NOT NULL DEFAULT 0 CHECK (attempts >= 0),
    attempts_at_replay int NOT NULL DEFAULT 0 CHECK (attempts_at_replay >= 0),
    replay_count       int NOT NULL DEFAULT 0 CHECK (replay_count >= 0),
    lease_expirations  int NOT NULL DEFAULT 0 CHECK (lease_expirations >= 0),
    next_retry_at      timestamptz,
    locked_until       timestamptz,
    lease_token        uuid,
    last_error         text,
    downstream_tx_id   text,
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now(),
    UNIQUE (source, event_id),
    CHECK ((status = 'PROCESSING') = (locked_until IS NOT NULL)),
    CHECK ((status = 'PROCESSING') = (lease_token IS NOT NULL))
);

CREATE INDEX webhook_events_due_idx ON webhook_events (status, next_retry_at)
    WHERE status IN ('RECEIVED','RETRY_SCHEDULED');

CREATE TABLE delivery_attempts (
    id             bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id       uuid NOT NULL REFERENCES webhook_events(id) ON DELETE RESTRICT,
    attempt_number int NOT NULL CHECK (attempt_number >= 1),
    outcome        text NOT NULL CHECK (outcome IN ('STARTED','SUCCESS','FAILED')),
    http_status    int,
    error_message  text,
    created_at     timestamptz NOT NULL DEFAULT now(),
    UNIQUE (event_id, attempt_number, outcome)
);

CREATE TABLE replay_audit (
    id              bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id        uuid NOT NULL REFERENCES webhook_events(id) ON DELETE RESTRICT,
    previous_status text NOT NULL,
    actor           text NOT NULL,
    reason          text,
    created_at      timestamptz NOT NULL DEFAULT now()
);

COMMIT;