"""Bucket storage backends: Redis in prod, in-memory for tests."""
from utils.redis_client import client

def get_bucket(key):
    """Read the current token count for a key."""
    if client is not None:
        return int(client.get(f"bucket:{key}") or 0)
    return _MEM.get(key, 0)

def put_bucket(key, value):
    """Persist the decremented token count."""
    if client is not None:
        client.set(f"bucket:{key}", value)
    _MEM[key] = value

_MEM = {}
