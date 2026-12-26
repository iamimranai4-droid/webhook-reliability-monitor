import asyncio

from fastapi import Request

from app.config import get_settings
from app.ingestion import receive


def test_oversized_body_is_not_read_to_the_end(monkeypatch):
    monkeypatch.setenv("DATABASE_URL", "postgresql://unused")
    monkeypatch.setenv("WEBHOOK_SECRET_STORE", "s" * 32)
    monkeypatch.setenv("ADMIN_API_KEY", "a" * 16)
    get_settings.cache_clear()
    chunks_read = []

    async def fake_network():
        # Offers 100 chunks of 100 KB (10 MB in total).
        chunks_read.append(1)
        more = len(chunks_read) < 100
        return {"type": "http.request", "body": b"x" * 100_000, "more_body": more}

    request = Request({"type": "http", "method": "POST", "headers": []}, fake_network)
    response = asyncio.run(receive(request, "shop"))
    get_settings.cache_clear()

    assert response.status_code == 413
    assert len(chunks_read) == 11  # stopped as soon as it passed 1 MB