from contextlib import asynccontextmanager

import psycopg
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, JSONResponse

from app.config import get_settings
from app.db import create_pool
from app.events import router as events_router
from app.history import router as history_router
from app.ingestion import router as ingestion_router


@asynccontextmanager
async def lifespan(app: FastAPI):
    pool = create_pool(get_settings().database_url.get_secret_value())
    pool.open()
    app.state.pool = pool
    try:
        yield
    finally:
        pool.close()


app = FastAPI(title="Webhook Reliability Monitor", lifespan=lifespan)
app.include_router(ingestion_router)
app.include_router(events_router)
# Must come after events_router, so /events/summary is not read as an id.
app.include_router(history_router)


@app.exception_handler(psycopg.OperationalError)
def database_unavailable(request: Request, exc: psycopg.OperationalError):
    return JSONResponse(status_code=503, content={"detail": "database unavailable"})


@app.get("/")
def dashboard():
    return FileResponse("app/templates/dashboard.html")


@app.get("/healthz")
def healthz():
    return {"status": "ok"}


@app.get("/readyz")
def readyz(request: Request):
    try:
        with request.app.state.pool.connection() as conn:
            conn.execute("SELECT 1")
    except Exception:
        return JSONResponse(status_code=503, content={"status": "unavailable"})
    return {"status": "ready"}


@app.get("/workerz")
def workerz(request: Request):
    """200 only if the worker reported in during the last 30 seconds."""
    with request.app.state.pool.connection() as conn:
        row = conn.execute(
            "SELECT now() - last_seen < interval '30 seconds' "
            "FROM heartbeats WHERE name = 'worker'"
        ).fetchone()
    if row and row[0]:
        return {"status": "alive"}
    return JSONResponse(status_code=503, content={"status": "no recent heartbeat"})