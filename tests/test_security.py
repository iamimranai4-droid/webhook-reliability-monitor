import time

from app.security import sign, verify_signature

SECRET = "test-secret"
BODY = b'{"event_id": "evt_1"}'


def check(timestamp, signature, body=BODY):
    return verify_signature(SECRET, timestamp, signature, body, 300)


def test_valid_signature_is_accepted():
    now = str(int(time.time()))
    assert check(now, sign(SECRET, now, BODY))


def test_changed_body_is_rejected():
    now = str(int(time.time()))
    assert not check(now, sign(SECRET, now, BODY), b'{"event_id": "evt_2"}')


def test_old_timestamp_is_rejected():
    old = str(int(time.time()) - 600)
    assert not check(old, sign(SECRET, old, BODY))


def test_missing_headers_are_rejected():
    assert not check(None, None)


def test_huge_timestamp_is_rejected_without_crashing():
    assert not check("9" * 400, "x")