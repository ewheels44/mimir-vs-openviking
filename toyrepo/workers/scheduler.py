"""Cron-like scheduler that wakes the retry worker on an interval."""
from workers.retry_worker import drain

INTERVAL_SECONDS = 300

def tick():
    """Invoke one drain cycle."""
    drain()
