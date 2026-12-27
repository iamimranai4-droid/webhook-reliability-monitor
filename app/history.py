from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Request
from psycopg.rows import dict_row

from app.events import require_api_key

router = APIRouter(prefix="/events", dependencies=[Depends(require_api_key)])

# The payload is left out on purpose: it may hold personal data.
EVENT = """
SELECT id, source, event_id, event_type, status, received_count, conflict_count,
       attempts, replay_count, lease_expirations, next_retry_at, downstream_tx_id,
       last_error, created_at, updated_at
FROM webhook_events WHERE id = %s
"""

ATTEMPTS = """
SELECT attempt_number, outcome, http_status, error_message, duration_ms, lease_token, created_at
FROM delivery_attempts WHERE event_id = %s ORDER BY id
"""


def find_event(conn, id: UUID) -> dict:
    event = conn.cursor(row_factory=dict_row).execute(EVENT, (id,)).fetchone()
    if event is None:
        raise HTTPException(status_code=404, detail="event not found")
    return event


@router.get("/{id}")
def event_detail(request: Request, id: UUID):
    with request.app.state.pool.connection() as conn:
        return find_event(conn, id)


@router.get("/{id}/attempts")
def event_attempts(request: Request, id: UUID):
    with request.app.state.pool.connection() as conn:
        find_event(conn, id)
        return conn.cursor(row_factory=dict_row).execute(ATTEMPTS, (id,)).fetchall()