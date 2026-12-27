from test_webhooks import ADMIN, client, db  # reuse the test database setup

INSERT = """
INSERT INTO webhook_events (source, event_id, event_type, payload, payload_hash, status)
SELECT 'shop', g::text, 't', '{}', 'h', 'DEAD_LETTER' FROM generate_series(1, 150) g
"""


def test_every_dead_letter_is_returned_not_only_100(client, db):
    db.execute(INSERT)
    response = client.get("/events/dead-letters", headers=ADMIN)
    assert response.status_code == 200
    assert len(response.json()) == 150