import hashlib
import json

import psycopg
from fastapi import APIRouter, Path, Request
from fastapi.concurrency import run_in_threadpool
from fastapi.responses import JSONResponse
from psycopg.types.json import Jsonb
from pydantic import BaseModel, Field, ValidationError

from app.config import get_settings
from app.security import verify_signature

router = APIRouter()
MAX_BODY_BYTES = 1_000_000


class Event(BaseModel):
    event_id: str = Field(min_length=1, max_length=200)
    event_type: str = Field(min_length=1, max_length=100)
    data: dict


SAVE_EVENT = """
INSERT INTO webhook_events (source, event_id, event_type, payload, payload_hash)
VALUES (%(source)s, %(event_id)s, %(event_type)s, %(payload)s, %(hash)s)
ON CONFLICT (source, event_id) DO UPDATE SET
    received_count = webhook_events.received_count + 1,
    conflict_count = webhook_events.conflict_count
        + (webhook_events.payload_hash <> EXCLUDED.payload_hash)::int,
    updated_at = now()
RETURNING received_count, payload_hash <> %(hash)s
"""


def error(status: int, message: str) -> JSONResponse:
    return JSONResponse(status_code=status, content={"error": message})


def save_event(pool, values: dict):
    # Leaving the "with" block commits, so the event is stored before we reply.
    with pool.connection() as conn:
        return conn.execute(SAVE_EVENT, values).fetchone()


@router.post("/webhooks/{source}", status_code=202)
async def receive(request: Request, source: str = Path(pattern="^[a-z0-9_-]{1,50}$")):
    settings = get_settings()
    # Read piece by piece, so an oversized request is refused early.
    received = bytearray()
    async for chunk in request.stream():
        received += chunk
        if len(received) > MAX_BODY_BYTES:
            return error(413, "payload too large")
    body = bytes(received)
    secret = settings.secret_for(source)
    if secret is None or not verify_signature(
        secret.get_secret_value(),
        request.headers.get("X-Webhook-Timestamp"),
        request.headers.get("X-Webhook-Signature"),
        body,
        settings.signature_tolerance_seconds,
    ):
        return error(401, "invalid signature")
    try:
        event = Event.model_validate_json(body)
        values = {
            "source": source,
            "event_id": event.event_id,
            "event_type": event.event_type,
            "payload": Jsonb(json.loads(body)),
            "hash": hashlib.sha256(body).hexdigest(),
        }
        count, conflict = await run_in_threadpool(save_event, request.app.state.pool, values)
    except (ValidationError, psycopg.DataError):
        return error(422, "invalid event")
    except psycopg.OperationalError:
        return error(503, "database unavailable")
    return {"duplicate": count > 1, "received_count": count, "payload_conflict": conflict}