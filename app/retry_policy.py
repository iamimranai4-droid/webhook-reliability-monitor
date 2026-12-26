import random

INITIAL_DELAY = 2
MAX_DELAY = 60
MAX_RETRY_AFTER = 3600


def is_transient_error(status: int | None) -> bool:
    """None means no response at all (timeout or connection refused)."""
    if status is None:
        return True
    return status in (408, 429) or 500 <= status <= 599


def retry_delay(attempt: int, retry_after: str | None = None) -> float:
    """Seconds to wait after failed attempt number 1, 2, 3..."""
    if retry_after and retry_after.isdecimal():
        return min(int(retry_after), MAX_RETRY_AFTER)
    delay = min(MAX_DELAY, INITIAL_DELAY * 2 ** (attempt - 1))
    return delay + random.uniform(0, 1)