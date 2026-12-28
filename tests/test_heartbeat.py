from test_webhooks import client, db  # reuse the test database setup

from app.worker import BEAT


def test_workerz_is_ok_after_a_heartbeat(client, db):
    db.execute(BEAT)
    assert client.get("/workerz").status_code == 200


def test_workerz_fails_when_the_heartbeat_is_old_or_missing(client, db):
    db.execute("DELETE FROM heartbeats")
    assert client.get("/workerz").status_code == 503
    db.execute(BEAT)
    db.execute("UPDATE heartbeats SET last_seen = now() - interval '1 minute'")
    assert client.get("/workerz").status_code == 503