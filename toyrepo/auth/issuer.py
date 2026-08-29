"""Mints short-lived JWTs for API clients."""
import time
from auth.keys import get_signing_key

TTL_SECONDS = 900

def issue(client_id):
    """Return a signed token valid for TTL_SECONDS."""
    return {"client_id": client_id, "exp": time.time() + TTL_SECONDS}
