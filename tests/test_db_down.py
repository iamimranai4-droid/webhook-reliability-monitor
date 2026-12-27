import pytest
from fastapi.testclient import TestClient

from app.config import get_settings
from app.main import app

KEY = "a" * 16
EVENT_ID = "00000000-0000-0000-0000-000000000000"


@pytest.fixture
def client(monkeypatch):
    # Nothing listens on port 1, so this is a database outage.
    monkeypatch.setenv("DATABASE_URL", "postgresql://x:x@127.0.0.1:1/x")
    monkeypatch.setenv("WEBHOOK_SECRET_STORE", "s" * 32)
    monkeypatch.setenv("ADMIN_API_KEY", KEY)
    get_settings.cache_clear()
    with TestClient(app) as test_client:
        yield test_client
    get_settings.cache_clear()


def test_event_list_returns_503_without_database(client):
    response = client.get("/events", headers={"X-API-Key": KEY})
    assert response.status_code == 503


def test_replay_returns_503_without_database(client):
    headers = {"X-API-Key": KEY, "X-Actor": "tester"}
    response = client.post(f"/events/{EVENT_ID}/replay", headers=headers)
    assert response.status_code == 503