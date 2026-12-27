from test_webhooks import client, db, send  # reuse the test database setup

from app.worker import claim, finish


def test_attempts_record_the_lease_and_duration(client, db):
    send(client)
    event = claim(db)
    finish(db, event, 200, "tx-1", None, None, duration_ms=42)
    rows = db.execute("SELECT * FROM delivery_attempts ORDER BY id").fetchall()
    assert [(r["outcome"], r["duration_ms"]) for r in rows] == [("STARTED", None), ("SUCCESS", 42)]
    assert all(r["lease_token"] == event["lease_token"] for r in rows)