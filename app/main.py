from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse

from app.config import get_settings
from app.db import create_pool
from app.ingestion import router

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

app.include_router(router)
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
from app.events import router as events_router
app.include_router(events_router)
from fastapi.responses import FileResponse


@app.get("/")
def dashboard():
    return FileResponse("app/templates/dashboard.html")