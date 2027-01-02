
import logging
import os
import time
from urllib.parse import quote

import httpx
import psycopg
from psycopg.rows import dict_row

from app.config import get_settings
from app.retry_policy import is_transient_error, retry_delay

DOWNSTREAM_URL = os.getenv("DOWNSTREAM_URL", "http://127.0.0.1:9100/process")
MAX_ATTEMPTS = 5
# An event not delivered within this time waits for a person instead.
MAX_EVENT_AGE_HOURS = int(os.getenv("MAX_EVENT_AGE_HOURS", "24"))
log = logging.getLogger("worker")

CLAIM = """
UPDATE webhook_events
SET status = 'PROCESSING', attempts = attempts + 1, lease_token = gen_random_uuid(),
    locked_until = now() + interval '60 seconds', updated_at = now()
WHERE id = (
    SELECT id FROM webhook_events
    WHERE status = 'RECEIVED'
       OR (status = 'RETRY_SCHEDULED' AND next_retry_at <= now())
    ORDER BY created_at
    FOR UPDATE SKIP LOCKED
    LIMIT 1
)
RETURNING *
"""

RECORD = """
INSERT INTO delivery_attempts
    (event_id, attempt_number, lease_token, outcome, http_status, error_message, duration_ms)
VALUES (%s, %s, %s, %s, %s, %s, %s)
"""

# The lease_token condition stops an old worker from overwriting newer work.
FINISH = """
UPDATE webhook_events
SET status = %(status)s, downstream_tx_id = %(tx_id)s, last_error = %(error)s,
    next_retry_at = now() + make_interval(secs => %(delay)s::float8),
    locked_until = NULL, lease_token = NULL, updated_at = now()
WHERE id = %(id)s AND status = 'PROCESSING' AND lease_token = %(token)s
"""

# Recovers events whose worker died. After 3 crashes the event is given up.
REAP = """
UPDATE webhook_events
SET status = CASE WHEN lease_expirations >= 2 THEN 'DEAD_LETTER' ELSE 'RETRY_SCHEDULED' END,
    lease_expirations = lease_expirations + 1, next_retry_at = now(),
    locked_until = NULL, lease_token = NULL, last_error = 'lease expired', updated_at = now()
WHERE status = 'PROCESSING' AND locked_until < now()
RETURNING event_id, status
"""

# "I am alive." If this stops being updated, the worker is stopped or stuck.
BEAT = """
INSERT INTO heartbeats (name, last_seen) VALUES ('worker', now())
ON CONFLICT (name) DO UPDATE SET last_seen = now()
"""

# Runs before every claim, so an old event is never delivered late by surprise.
EXPIRE = """
UPDATE webhook_events
SET status = 'DEAD_LETTER', next_retry_at = NULL, updated_at = now(),
    last_error = 'too old: not delivered within ' || %(hours)s::int || ' hours'
WHERE status IN ('RECEIVED', 'RETRY_SCHEDULED')
  AND window_started_at < now() - make_interval(hours => %(hours)s::int)
RETURNING event_id
"""


def claim(conn):
    with conn.transaction():
        for row in conn.execute(REAP).fetchall():
            log.warning("%s: lease expired, now %s", row["event_id"], row["status"])
        for row in conn.execute(EXPIRE, {"hours": MAX_EVENT_AGE_HOURS}).fetchall():
            log.warning("%s: too old, now DEAD_LETTER", row["event_id"])
        event = conn.execute(CLAIM).fetchone()
        if event:
            conn.execute(RECORD, (
                event["id"], event["attempts"], event["lease_token"], "STARTED", None, None, None
            ))
    return event


def deliver(client, event):
    """Returns (http_status, tx_id, error, retry_after)."""
    # The same key on every retry, so the downstream runs the job only once.
    key = f"webhook:{event['source']}:{quote(event['event_id'], safe='')}"
    try:
        response = client.post(
            DOWNSTREAM_URL, json=event["payload"], headers={"Idempotency-Key": key}
        )
    except httpx.HTTPError as exc:
        return None, None, type(exc).__name__, None
    status = response.status_code
    if response.is_success:
        try:
            return status, response.json()["tx_id"], None, None
        except (ValueError, KeyError, TypeError):
            return None, None, "invalid downstream reply", None
    return status, None, f"HTTP {status}", response.headers.get("Retry-After")


def finish(conn, event, status, tx_id, error, retry_after, duration_ms=None):
    delay = None
    tries = event["attempts"] - event["attempts_at_replay"]
    if error is None:
        new_status = "SUCCEEDED"
    elif is_transient_error(status) and tries < MAX_ATTEMPTS:
        new_status = "RETRY_SCHEDULED"
        delay = retry_delay(tries, retry_after)
    else:
        new_status = "DEAD_LETTER"

    with conn.transaction():
        outcome = "SUCCESS" if error is None else "FAILED"
        conn.execute(RECORD, (
            event["id"], event["attempts"], event["lease_token"], outcome, status, error,
            duration_ms,
        ))
        updated = conn.execute(FINISH, {
            "status": new_status, "tx_id": tx_id, "error": error, "delay": delay,
            "id": event["id"], "token": event["lease_token"],
        }).rowcount
    if updated:
        log.info("%s attempt %s: %s %s", event["event_id"], event["attempts"], new_status, error or "")
    else:
        log.warning("%s: lease lost, state not changed", event["event_id"])


def main():
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    logging.getLogger("httpx").setLevel(logging.WARNING)
    url = get_settings().database_url.get_secret_value()
    log.info("worker started")
    with httpx.Client(timeout=10) as client:
        while True:
            try:
                with psycopg.connect(url, autocommit=True, row_factory=dict_row) as conn:
                    while True:
                        conn.execute(BEAT)
                        event = claim(conn)
                        if event:
                            started = time.monotonic()
                            result = deliver(client, event)
                            duration_ms = round((time.monotonic() - started) * 1000)
                            finish(conn, event, *result, duration_ms=duration_ms)
                        else:
                            time.sleep(1)
            except psycopg.OperationalError:
                log.warning("database unavailable, retrying in 3 seconds")
                time.sleep(3)


if __name__ == "__main__":
    try:
        main()
    except KeyboardInterrupt:
        pass