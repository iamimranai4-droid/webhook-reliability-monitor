
# Webhook Reliability & Integration Monitor

A portfolio project that stores webhooks safely, processes them in the
background and recovers from failures. It uses a mock downstream service.

## Features
- HMAC-signed intake from listed sources, with duplicate detection
- Worker with retries, dead-letter state and lease recovery
- Idempotency keys so the mock service does not repeat a job
- Attempt history, audited replay, dashboard and n8n email alerts

## Setup (Windows cmd)
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    copy .env.example .env
    docker compose up -d --build --wait
    docker compose exec -T db psql -U webhook -d webhook_monitor < sql\001_init.sql
    docker compose exec -T db psql -U webhook -d webhook_monitor < sql\002_attempt_history.sql

## Run (two windows)
    uvicorn app.main:app --reload
    python -m app.worker

Dashboard: http://127.0.0.1:8000 (key: ADMIN_API_KEY)
Send a test event: `python send.py evt_1 1`

## Crash demo
With the worker stopped: `python send.py evt_crash 1`, then `python crash_demo.py`.
Wait 60 seconds and start the worker. The mock service returns the same
transaction ID, so the job is not repeated.

## n8n alerts
Open http://localhost:5679, import `workflows/dlq_alert.json`, add the
header (X-API-Key) and SMTP (mailpit:1025) credentials, then publish.
Emails appear at http://localhost:8027.

## Tests
    docker compose exec db createdb -U webhook webhook_monitor_test
    docker compose exec -T db psql -U webhook -d webhook_monitor_test < sql\001_init.sql
    docker compose exec -T db psql -U webhook -d webhook_monitor_test < sql\002_attempt_history.sql
    python -m pytest -q

Tests expect the database password `devpass123`.

## Limitations
- Not production ready and not exactly-once
- One shared admin key; the actor name is self-reported
- No event ordering, payload retention policy or metrics
- The app and worker run outside Docker

Built with AI assistance.