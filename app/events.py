
import hashlib
from uuid import UUID

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request
from psycopg.rows import dict_row


def require_api_key(request: Request, x_api_key: str = Header(default="")) -> dict:
    """Finds the account that owns this key. Only key hashes are stored."""
    key_hash = hashlib.sha256(x_api_key.encode()).hexdigest()
    with request.app.state.pool.connection() as conn:
        row = conn.execute(
            "SELECT username, role FROM operators WHERE key_hash = %s", (key_hash,)
        ).fetchone()
    if row is None:
        raise HTTPException(status_code=401, detail="invalid API key")
    return {"username": row[0], "role": row[1]}


def require_operator(user: dict = Depends(require_api_key)) -> dict:
    if user["role"] != "operator":
        raise HTTPException(status_code=403, detail="only operators can replay")
    return user


# Every route in this router needs a valid key.
router = APIRouter(prefix="/events", dependencies=[Depends(require_api_key)])

LIST = """
SELECT id, source, event_id, status, received_count, attempts, replay_count, last_error
FROM webhook_events
WHERE (%(status)s::text IS NULL OR status = %(status)s)
ORDER BY created_at DESC
LIMIT %(limit)s
"""

REQUEUE = """
UPDATE webhook_events
SET status = 'RETRY_SCHEDULED', next_retry_at = now(), window_started_at = now(), replay_count = replay_count + 1,
    attempts_at_replay = attempts, lease_expirations = 0, last_error = NULL,
    updated_at = now()
WHERE id = %s
"""


@router.get("")
def list_events(
    request: Request, status: str | None = None, limit: int = Query(20, ge=1, le=100)
):
    with request.app.state.pool.connection() as conn:
        cursor = conn.cursor(row_factory=dict_row)
        return cursor.execute(LIST, {"status": status, "limit": limit}).fetchall()


@router.post("/{id}/replay")
def replay(
    request: Request,
    id: UUID,
    reason: str = Query(min_length=3, max_length=500),
    user: dict = Depends(require_operator),
):
    # One transaction: the audit record and the re-queue happen together or not at all.
    with request.app.state.pool.connection() as conn:
        row = conn.execute(
            "SELECT status FROM webhook_events WHERE id = %s FOR UPDATE", (id,)
        ).fetchone()
        if row is None:
            raise HTTPException(status_code=404, detail="event not found")
        if row[0] != "DEAD_LETTER":
            raise HTTPException(status_code=409, detail="only DEAD_LETTER events can be replayed")
        conn.execute(
            "INSERT INTO replay_audit (event_id, previous_status, actor, reason) "
            "VALUES (%s, %s, %s, %s)",
            (id, row[0], user["username"], reason),
        )
        conn.execute(REQUEUE, (id,))
    return {"status": "RETRY_SCHEDULED"}


@router.get("/summary")
def summary(request: Request):
    with request.app.state.pool.connection() as conn:
        rows = conn.execute("SELECT status, count(*) FROM webhook_events GROUP BY status")
        return dict(rows.fetchall())


@router.get("/dead-letters")
def dead_letters(request: Request):
    """All dead letters for alerting, without the page limit of the list."""
    with request.app.state.pool.connection() as conn:
        cursor = conn.cursor(row_factory=dict_row)
        return cursor.execute(
            "SELECT id, source, event_id, attempts, last_error "
            "FROM webhook_events WHERE status = 'DEAD_LETTER' ORDER BY created_at"
        ).fetchall()