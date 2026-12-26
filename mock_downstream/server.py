import os
import sqlite3
import uuid

from fastapi import FastAPI, Header, HTTPException

DB_PATH = os.getenv("DB_PATH", "downstream.db")
app = FastAPI(title="Mock downstream")
fail_status = 0


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.execute("CREATE TABLE IF NOT EXISTS results (key TEXT PRIMARY KEY, tx_id TEXT NOT NULL)")
    return conn


@app.get("/health")
def health():
    return {"status": "ok", "fail_status": fail_status}


@app.post("/admin/fail")
def set_failure(status: int = 0):
    global fail_status
    fail_status = status
    return {"fail_status": fail_status}


@app.post("/process")
def process(idempotency_key: str = Header()):
    if fail_status:
        raise HTTPException(status_code=fail_status, detail="simulated failure")
    conn = connect()
    try:
        with conn:  # one transaction: a key is saved only once
            cursor = conn.execute(
                "INSERT OR IGNORE INTO results VALUES (?, ?)", (idempotency_key, str(uuid.uuid4()))
            )
            tx_id = conn.execute(
                "SELECT tx_id FROM results WHERE key = ?", (idempotency_key,)
            ).fetchone()[0]
        return {"tx_id": tx_id, "repeat": cursor.rowcount == 0}
    finally:
        conn.close()