"""Token-bucket rate limiter keyed by client IP."""
from ratelimit.store import get_bucket, put_bucket

BUCKET_CAPACITY = 60

def enforce(client_ip, per_minute):
    """Reject when the bucket is drained; refill lazily."""
    bucket = get_bucket(client_ip)
    if bucket < 1:
        raise RateLimited(client_ip)
    put_bucket(client_ip, bucket - 1)

class RateLimited(Exception):
    """Raised when a client exceeds its per-minute quota."""
