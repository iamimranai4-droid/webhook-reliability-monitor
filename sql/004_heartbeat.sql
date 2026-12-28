CREATE TABLE IF NOT EXISTS heartbeats (
    name      text PRIMARY KEY,
    last_seen timestamptz NOT NULL
);