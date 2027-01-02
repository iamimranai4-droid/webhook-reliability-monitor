import psycopg
import pytest
from test_webhooks import ADMIN, client, db, dead_letter, send  # reuse the test setup


def refused(db, sql):
    with pytest.raises(psycopg.errors.RaiseException):
        db.execute(sql)


def test_attempts_cannot_be_changed_or_deleted(client, db):
    send(client)
    db.execute(
        "INSERT INTO delivery_attempts (event_id, attempt_number, outcome) "
        "SELECT id, 1, 'STARTED' FROM webhook_events"
    )
    refused(db, "UPDATE delivery_attempts SET outcome = 'SUCCESS'")
    refused(db, "DELETE FROM delivery_attempts")


def test_replay_records_cannot_be_changed_or_deleted(client, db):
    client.post(dead_letter(client, db) + "?reason=test", headers=ADMIN)
    refused(db, "UPDATE replay_audit SET actor = 'someone else'")
    refused(db, "DELETE FROM replay_audit")


def test_history_cannot_be_emptied(client, db):
    db.execute("SET app.allow_truncate = 'off'")
    refused(db, "TRUNCATE delivery_attempts")
    refused(db, "TRUNCATE replay_audit")


def test_the_original_event_cannot_be_rewritten(client, db):
    send(client)
    refused(db, """UPDATE webhook_events SET payload = '{"changed": true}'""")
    refused(db, "UPDATE webhook_events SET event_id = 'other'")
    db.execute("UPDATE webhook_events SET received_count = received_count + 1")  # allowed