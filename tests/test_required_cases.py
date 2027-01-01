import time
from concurrent.futures import ThreadPoolExecutor

from fastapi.testclient import TestClient
from test_webhooks import ADMIN, client, db, dead_letter  # reuse the test setup

from app.config import get_settings
from app.main import app
from app.security import sign


def test_webhook_is_not_accepted_when_the_database_is_down(monkeypatch):
    secret = "s" * 32
    # Nothing listens on port 1, so this is a database outage.
    monkeypatch.setenv("DATABASE_URL", "postgresql://x:x@127.0.0.1:1/x")
    monkeypatch.setenv("WEBHOOK_SECRET_STORE", secret)
    get_settings.cache_clear()
    body = b'{"event_id": "evt_1", "event_type": "t", "data": {}}'
    now = str(int(time.time()))
    headers = {"X-Webhook-Timestamp": now, "X-Webhook-Signature": sign(secret, now, body)}
    with TestClient(app) as test_client:
        response = test_client.post("/webhooks/shop", content=body, headers=headers)
    get_settings.cache_clear()
    assert response.status_code == 503  # never 202: the event was not saved


def test_five_replays_at_once_only_one_wins(client, db):
    url = dead_letter(client, db) + "?reason=service+restored"
    with ThreadPoolExecutor(max_workers=5) as pool:
        codes = list(pool.map(lambda _: client.post(url, headers=ADMIN).status_code, range(5)))
    assert sorted(codes) == [200, 409, 409, 409, 409]
    assert db.execute("SELECT count(*) AS n FROM replay_audit").fetchone()["n"] == 1