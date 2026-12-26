from app.retry_policy import is_transient_error, retry_delay


def test_temporary_errors_are_retried():
    for status in (None, 408, 429, 500, 502, 503, 504):
        assert is_transient_error(status)


def test_permanent_errors_are_not_retried():
    for status in (400, 401, 403, 404, 422):
        assert not is_transient_error(status)


def test_delay_grows_and_is_capped():
    assert 2 <= retry_delay(1) <= 3
    assert 8 <= retry_delay(3) <= 9
    assert 60 <= retry_delay(20) <= 61


def test_retry_after_header_is_used():
    assert retry_delay(1, "30") == 30