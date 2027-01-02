
import hashlib
import json
import time

import psycopg
import pytest
from fastapi.testclient import TestClient
from psycopg.rows import dict_row

from app.config import get_settings
from app.main import app
from app.security import sign
from app.worker import claim, finish

# A separate database, so tests never touch your real events.
TEST_DB = "postgresql://webhook:devpass123@127.0.0.1:5440/webhook_monitor_test"
SECRET = "test-secret-test-secret-test-secret"
ADMIN = {"X-API-Key": "test-operator-key"}
VIEWER = {"X-API-Key": "test-viewer-key"}


def connect():
    return psycopg.connect(TEST_DB, autocommit=True, row_factory=dict_row)


@pytest.fixture
def db():
    with connect() as conn:
        conn.execute("SET app.allow_truncate = 'on'")
        conn.execute("TRUNCATE replay_audit, delivery_attempts, webhook_events, operators")
        for name, role, headers in (("alice", "operator", ADMIN), ("bob", "viewer", VIEWER)):
            key_hash = hashlib.sha256(headers["X-API-Key"].encode()).hexdigest()
            conn.execute(
                "INSERT INTO operators (username, key_hash, role) VALUES (%s, %s, %s)",
                (name, key_hash, role),
            )
        yield conn


@pytest.fixture
def client(db, monkeypatch):
    monkeypatch.setenv("DATABASE_URL", TEST_DB)
    monkeypatch.setenv("WEBHOOK_SECRET_STORE", SECRET)
    get_settings.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def send(client, event_id="evt_1", signature=None):
    body = json.dumps({"event_id": event_id, "event_type": "t", "data": {}}).encode()
    now = str(int(time.time()))
    headers = {
        "X-Webhook-Timestamp": now,
        "X-Webhook-Signature": signature or sign(SECRET, now, body),
    }
    return client.post("/webhooks/shop", content=body, headers=headers)


def event_row(db):
    return db.execute("SELECT * FROM webhook_events").fetchone()


def dead_letter(client, db):
    send(client)
    finish(db, claim(db), 422, None, "HTTP 422", None)
    return f"/events/{event_row(db)['id']}/replay"


def test_bad_signature_is_rejected_and_not_stored(client, db):
    assert send(client, signature="wrong").status_code == 401
    assert event_row(db) is None


def test_invalid_event_is_rejected(client):
    assert send(client, event_id="").status_code == 422


def test_five_deliveries_make_one_row(client, db):
    for _ in range(5):
        assert send(client).status_code == 202
    assert db.execute("SELECT count(*) AS n FROM webhook_events").fetchone()["n"] == 1
    assert event_row(db)["received_count"] == 5


def test_two_workers_never_get_the_same_event(client, db):
    send(client, "evt_1")
    send(client, "evt_2")
    with connect() as other, db.transaction():
        first = claim(db)  # still locked: this transaction is open
        second = claim(other)
    assert first["id"] != second["id"]


def test_outage_reaches_dead_letter_and_replay_recovers(client, db):
    send(client)
    for _ in range(5):
        db.execute("UPDATE webhook_events SET next_retry_at = now()")  # skip the wait
        finish(db, claim(db), 503, None, "HTTP 503", None)
    event = event_row(db)
    assert event["status"] == "DEAD_LETTER"

    url = f"/events/{event['id']}/replay?reason=service+restored"
    assert client.post(url, headers=ADMIN).status_code == 200
    finish(db, claim(db), 200, "tx-1", None, None)
    event = event_row(db)
    assert (event["status"], event["attempts"], event["replay_count"]) == ("SUCCEEDED", 6, 1)


def test_replay_records_the_account_name(client, db):
    url = dead_letter(client, db)
    client.post(url + "?reason=fixed+data", headers=ADMIN)
    audit = db.execute("SELECT actor, reason FROM replay_audit").fetchone()
    assert (audit["actor"], audit["reason"]) == ("alice", "fixed data")


def test_replay_needs_the_api_key(client, db):
    url = dead_letter(client, db)
    assert client.post(url + "?reason=test").status_code == 401


def test_viewer_can_look_but_not_replay(client, db):
    url = dead_letter(client, db)
    assert client.get("/events", headers=VIEWER).status_code == 200
    assert client.post(url + "?reason=test", headers=VIEWER).status_code == 403
    assert event_row(db)["status"] == "DEAD_LETTER"


def test_replay_needs_a_reason(client, db):
    url = dead_letter(client, db)
    assert client.post(url, headers=ADMIN).status_code == 422


def test_stale_worker_cannot_overwrite_after_lease_expires(client, db):
    send(client)
    old = claim(db)
    db.execute("UPDATE webhook_events SET locked_until = now() - interval '1 second'")
    new = claim(db)  # the reaper frees it, then it is claimed again
    finish(db, old, 200, "old-tx", None, None)
    assert event_row(db)["status"] == "PROCESSING"
    finish(db, new, 200, "new-tx", None, None)
    assert event_row(db)["downstream_tx_id"] == "new-tx"


def test_unknown_source_is_rejected_even_with_a_valid_signature(client, db):
    body = b'{"event_id": "evt_1", "event_type": "t", "data": {}}'
    now = str(int(time.time()))
    headers = {"X-Webhook-Timestamp": now, "X-Webhook-Signature": sign(SECRET, now, body)}
    assert client.post("/webhooks/other", content=body, headers=headers).status_code == 401
    assert event_row(db) is None