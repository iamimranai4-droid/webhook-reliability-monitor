import os

import httpx
import psycopg
from psycopg.rows import dict_row

from app.config import get_settings
from app.worker import claim, deliver

url = get_settings().database_url.get_secret_value()
with psycopg.connect(url, autocommit=True, row_factory=dict_row) as conn:
    event = claim(conn)
    if event is None:
        raise SystemExit("no event waiting")
    with httpx.Client(timeout=10) as client:
        status, tx_id, error, _ = deliver(client, event)
    print("sent:", event["event_id"], status, tx_id or error, flush=True)
    print("CRASH before saving the result", flush=True)
    os._exit(1)