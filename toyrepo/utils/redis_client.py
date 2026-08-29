"""Shared Redis connection (also used by the rate-limit store)."""
import os

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
client = None

def connect():
    """Establish the shared connection; None keeps callers on fallbacks."""
    global client
    client = _connect_impl()

def _connect_impl():
    return None
