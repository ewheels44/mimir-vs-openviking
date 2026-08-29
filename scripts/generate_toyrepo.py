#!/usr/bin/env python3
"""Generate the toy codebase used by both retrieval arms.

Deterministic: same content every run. Each module has a docstring whose first
line becomes its L0 abstract; top-level functions become L1 entries.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "toyrepo"

FILES = {
"api/routes.py": '''"""HTTP endpoint registry for the payments API."""
from api.schemas import PaymentRequest
from api.middleware import rate_limit_and_auth
from billing.charge import charge_customer
from ratelimit.limiter import enforce

PAID_ENDPOINTS = {"/v1/charge": 10, "/v1/refund": 5}

def register_routes(app):
    """Wire payment endpoints to handlers behind middleware."""
    for path, limit in PAID_ENDPOINTS.items():
        app.add_route(path, rate_limit_and_auth(limit)(handle_charge))

def handle_charge(req: PaymentRequest):
    """Validate then hand off to billing."""
    charge_customer(req.customer_id, req.amount_cents)
''',
"api/schemas.py": '''"""Request/response models for the payments API."""

class PaymentRequest:
    """Inbound charge request payload."""
    def __init__(self, customer_id, amount_cents):
        self.customer_id = customer_id
        self.amount_cents = amount_cents
''',
"api/middleware.py": '''"""Middleware chain: rate limiting then authentication, in that order."""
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
''',
"ratelimit/limiter.py": '''"""Token-bucket rate limiter keyed by client IP."""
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
''',
"ratelimit/store.py": '''"""Bucket storage backends: Redis in prod, in-memory for tests."""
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
''',
"ratelimit/config.py": '''"""Rate-limit tuning knobs loaded from environment."""
import os

DEFAULT_PER_MINUTE = int(os.environ.get("RATE_LIMIT_PER_MINUTE", "60"))
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
''',
"auth/verifier.py": '''"""JWT verification for inbound API requests."""
from auth.keys import get_signing_key

def verify_token(auth_header):
    """Raise Unauthorized unless the bearer token is valid."""
    token = auth_header.removeprefix("Bearer ")
    return _decode(token)

def _decode(token):
    import json, base64
    payload_b64 = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload_b64 + "=="))
''',
"auth/issuer.py": '''"""Mints short-lived JWTs for API clients."""
import time
from auth.keys import get_signing_key

TTL_SECONDS = 900

def issue(client_id):
    """Return a signed token valid for TTL_SECONDS."""
    return {"client_id": client_id, "exp": time.time() + TTL_SECONDS}
''',
"auth/keys.py": '''"""Signing key loading with scheduled JWKS rotation."""
ROTATION_DAYS = 30

def get_signing_key(kid=None):
    """Return the active public key, refreshing JWKS if stale."""
    return _load_jwks()[kid or "current"]

def _load_jwks():
    return {"current": "key-material-placeholder"}
''',
"billing/charge.py": '''"""Charges a customer and enqueues retries on transient failure."""
from billing.invoices import create_invoice
from workers.retry_worker import enqueue_retry

class TransientChargeError(Exception):
    """Payment provider returned a retryable error."""

def charge_customer(customer_id, amount_cents):
    """Create the invoice; on transient provider errors, schedule a retry."""
    try:
        invoice_id = _call_provider(customer_id, amount_cents)
        create_invoice(customer_id, invoice_id, amount_cents)
        return invoice_id
    except TransientChargeError:
        enqueue_retry(customer_id, amount_cents)

def _call_provider(customer_id, amount_cents):
    if amount_cents < 0:
        raise ValueError("negative amount")
    return "inv_123"
''',
"billing/plans.py": '''"""Subscription plan catalog and price lookup."""
PLANS = {"starter": 1900, "growth": 9900, "scale": 49900}

def price_for(plan):
    """Return monthly price in cents for a plan name."""
    return PLANS[plan]
''',
"billing/invoices.py": '''"""Invoice persistence and status tracking."""
_STATUS = {}

def create_invoice(customer_id, invoice_id, amount_cents):
    """Record a new invoice in the pending state."""
    _STATUS[invoice_id] = {"customer": customer_id, "amount": amount_cents, "state": "pending"}
    return invoice_id

def mark_paid(invoice_id):
    """Transition an invoice to the paid state."""
    _STATUS[invoice_id]["state"] = "paid"
''',
"workers/retry_worker.py": '''"""Background worker that retries failed charges with backoff."""
import time
from billing.charge import _call_provider
from billing.invoices import create_invoice

QUEUE = []

def enqueue_retry(customer_id, amount_cents):
    """Push a failed charge onto the retry queue."""
    QUEUE.append({"customer_id": customer_id, "amount_cents": amount_cents, "attempts": 0})

def drain():
    """Process the retry queue; re-enqueues after backoff on failure."""
    while QUEUE:
        job = QUEUE.pop(0)
        try:
            invoice_id = _call_provider(job["customer_id"], job["amount_cents"])
            create_invoice(job["customer_id"], invoice_id, job["amount_cents"])
        except Exception:
            job["attempts"] += 1
            time.sleep(2 ** job["attempts"])
            QUEUE.append(job)
''',
"workers/scheduler.py": '''"""Cron-like scheduler that wakes the retry worker on an interval."""
from workers.retry_worker import drain

INTERVAL_SECONDS = 300

def tick():
    """Invoke one drain cycle."""
    drain()
''',
"utils/redis_client.py": '''"""Shared Redis connection (also used by the rate-limit store)."""
import os

REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
client = None

def connect():
    """Establish the shared connection; None keeps callers on fallbacks."""
    global client
    client = _connect_impl()

def _connect_impl():
    return None
''',
"utils/logging.py": '''"""Structured logging setup shared by all services."""
import json, sys

def log(event, **fields):
    """Emit one JSON log line to stdout."""
    print(json.dumps({"event": event, **fields}), file=sys.stderr)
''',
}

def generate():
    for rel, content in FILES.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f"wrote {len(FILES)} files under {ROOT}")

if __name__ == "__main__":
    generate()
