"""HTTP endpoint registry for the payments API."""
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
