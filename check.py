import time

import httpx

from app.config import get_settings
from app.security import sign

URL = "http://127.0.0.1:8000/webhooks/shop"
secret = get_settings().webhook_secret_store.get_secret_value()


def send(label, body, signature=None):
    now = str(int(time.time()))
    headers = {
        "X-Webhook-Timestamp": now,
        "X-Webhook-Signature": signature or sign(secret, now, body),
    }
    response = httpx.post(URL, content=body, headers=headers)
    print(label, response.status_code, response.text)


send("bad signature:", b"{}", "wrong")
send("missing event_id:", b'{"event_type": "x", "data": {}}')
send("changed payload:", b'{"event_id": "evt_1001", "event_type": "order.created", "data": {"amount": 999}}')