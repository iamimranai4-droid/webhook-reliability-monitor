from test_webhooks import ADMIN, client, db, event_row, send  # reuse the test setup

from app.worker import claim


def make_old(db, hours):
    db.execute(
        "UPDATE webhook_events SET window_started_at = now() - make_interval(hours => %s)",
        (hours,),
    )


def test_an_event_inside_the_limit_is_delivered(client, db):
    send(client)
    make_old(db, 23)
    assert claim(db) is not None


def test_an_old_event_goes_to_dead_letter_instead(client, db):
    send(client)
    make_old(db, 25)
    assert claim(db) is None
    event = event_row(db)
    assert event["status"] == "DEAD_LETTER"
    assert event["last_error"].startswith("too old")


def test_replaying_an_old_event_gives_it_a_new_window(client, db):
    send(client)
    make_old(db, 25)
    claim(db)
    url = f"/events/{event_row(db)['id']}/replay?reason=still+needed"
    assert client.post(url, headers=ADMIN).status_code == 200
    assert claim(db) is not None