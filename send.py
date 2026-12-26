import json
import sys
import time

import httpx

from app.config import get_settings
from app.security import sign

event_id = sys.argv[1]
times = int(sys.argv[2])
secret = get_settings().webhook_secret_store.get_secret_value()
body = json.dumps(
    {"event_id": event_id, "event_type": "order.created", "data": {"amount": 100}}
).encode()

for _ in range(times):
    now = str(int(time.time()))
    headers = {
        "X-Webhook-Timestamp": now,
        "X-Webhook-Signature": sign(secret, now, body),
    }
    response = httpx.post("http://127.0.0.1:8000/webhooks/shop", content=body, headers=headers)
    print(response.status_code, response.text)