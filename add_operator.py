import hashlib
import secrets
import sys

import psycopg

from app.config import get_settings

if len(sys.argv) != 3 or sys.argv[2] not in ("viewer", "operator"):
    raise SystemExit("usage: python add_operator.py NAME viewer|operator")
username, role = sys.argv[1], sys.argv[2]
key = secrets.token_urlsafe(24)

# Only a hash is stored, so a leaked database does not reveal the key.
with psycopg.connect(get_settings().database_url.get_secret_value()) as conn:
    conn.execute(
        "INSERT INTO operators (username, key_hash, role) VALUES (%s, %s, %s) "
        "ON CONFLICT (username) DO UPDATE SET key_hash = EXCLUDED.key_hash, role = EXCLUDED.role",
        (username, hashlib.sha256(key.encode()).hexdigest(), role),
    )
print(f"{username} ({role}) key: {key}")
print("Save it now. It cannot be shown again.")