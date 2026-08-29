"""Middleware chain: rate limiting then authentication, in that order."""
from ratelimit.limiter import enforce
from auth.verifier import verify_token

def rate_limit_and_auth(per_minute):
    """Compose the per-endpoint middleware stack."""
    def wrap(handler):
        def inner(req):
            enforce(req.client_ip, per_minute)
            verify_token(req.headers["Authorization"])
            return handler(req)
        return inner
    return wrap
