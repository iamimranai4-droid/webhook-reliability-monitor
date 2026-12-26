\# Webhook Reliability \& Integration Monitor



A portfolio project that stores webhooks safely, processes them in the

background and recovers from failures. It uses a mock downstream service.



\## Features

\- HMAC-signed intake, duplicate counting and changed-payload detection

\- Background worker with retries, dead-letter state and lease recovery

\- Idempotency keys so the mock service does not repeat a job

\- Audited replay, dashboard and n8n email alerts



\## Setup (Windows cmd)

&#x20;   python -m venv .venv

&#x20;   .venv\\Scripts\\activate

&#x20;   pip install -r requirements.txt

&#x20;   copy .env.example .env

&#x20;   docker compose up -d --build

&#x20;   docker compose exec -T db psql -U webhook -d webhook\_monitor < sql\\001\_init.sql



\## Run (two windows)

&#x20;   uvicorn app.main:app --reload

&#x20;   python -m app.worker



Dashboard: http://127.0.0.1:8000 (key: ADMIN\_API\_KEY)

Send a test event: `python send.py evt\_1 1`



\## n8n alerts

Open http://localhost:5679, import `workflows/dlq\_alert.json`, add the

header (X-API-Key) and SMTP (mailpit:1025) credentials, then publish.

Emails appear at http://localhost:8027.



\## Tests

&#x20;   docker compose exec db createdb -U webhook webhook\_monitor\_test

&#x20;   docker compose exec -T db psql -U webhook -d webhook\_monitor\_test < sql\\001\_init.sql

&#x20;   python -m pytest -q



Tests expect the database password `devpass123`.



\## Limitations

\- Not production ready and not exactly-once

\- One shared webhook secret and one admin key; the actor name is self-reported

\- No event ordering, payload retention policy or metrics

\- The app and worker run outside Docker



Built with AI assistance.

