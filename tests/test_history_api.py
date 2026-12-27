from test_webhooks import ADMIN, client, db, event_row, send  # reuse the test setup

from app.worker import claim, finish


def test_event_and_attempts_can_be_read_without_the_payload(client, db):
    send(client)
    finish(db, claim(db), 200, "tx-1", None, None, duration_ms=5)
    url = f"/events/{event_row(db)['id']}"

    detail = client.get(url, headers=ADMIN).json()
    assert detail["status"] == "SUCCEEDED"
    assert "payload" not in detail

    attempts = client.get(url + "/attempts", headers=ADMIN).json()
    assert [a["outcome"] for a in attempts] == ["STARTED", "SUCCESS"]


def test_history_needs_a_key_and_a_real_event(client, db):
    url = "/events/00000000-0000-0000-0000-000000000000"
    assert client.get(url).status_code == 401
    assert client.get(url, headers=ADMIN).status_code == 404
    assert client.get("/events/summary", headers=ADMIN).status_code == 200
