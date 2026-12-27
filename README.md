
# Webhook Reliability & Integration Monitor

A portfolio project that stores webhooks safely, processes them in the
background and recovers from failures. It uses a mock downstream service.

## Features
- HMAC-signed intake from listed sources, with duplicate detection
- Worker with retries, dead-letter state and lease recovery
- Idempotency keys so the mock service does not repeat a job
- Operator accounts (viewer or operator) with audited replay
- Attempt history, dashboard and n8n email alerts

## Setup (Windows cmd)
    copy .env.example .env
    docker compose up -d --build
    docker compose exec -T db psql -U webhook -d webhook_monitor < sql\001_init.sql
    docker compose exec -T db psql -U webhook -d webhook_monitor < sql\002_attempt_history.sql
    docker compose exec -T db psql -U webhook -d webhook_monitor < sql\003_operators.sql
    python -m venv .venv
    .venv\Scripts\activate
    pip install -r requirements.txt
    python add_operator.py yourname operator
    python add_operator.py n8n viewer

Run the three SQL files once. Each key is shown once, so keep it outside
this folder.

## Use
- Dashboard: http://127.0.0.1:8000 (use your own key)
- Send a test event: `python send.py evt_1 1`
- Worker logs: `docker compose logs worker --tail 20`
- After changing code: `docker compose up -d --build`

## Crash demo
    docker compose stop worker
    python send.py evt_crash 1
    python crash_demo.py
Wait 60 seconds, then run `docker compose start worker`. The mock service
returns the same transaction ID, so the job is not repeated.

## n8n alerts
Open http://localhost:5679, import `workflows/dlq_alert.json`, add the
header (X-API-Key: the n8n viewer key) and SMTP (mailpit:1025) credentials,
then publish. Emails appear at http://localhost:8027.

## Tests
    docker compose exec db createdb -U webhook webhook_monitor_test
    docker compose exec -T db psql -U webhook -d webhook_monitor_test < sql\001_init.sql
    docker compose exec -T db psql -U webhook -d webhook_monitor_test < sql\002_attempt_history.sql
    docker compose exec -T db psql -U webhook -d webhook_monitor_test < sql\003_operators.sql
    python -m pytest -q

Tests expect the database password `devpass123`.

## Limitations
- Not production ready and not exactly-once
- API keys do not expire
- No event ordering, payload retention policy or metrics

Built with AI assistance.