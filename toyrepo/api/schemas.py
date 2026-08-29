"""Request/response models and field validation for the payments API."""


def make_payment_request(customer_id, amount_cents):
    req = {'customer_id': customer_id,
        'amount_cents': amount_cents, 'idempotency_key': None}
    return req


def with_idempotency(req, key):
    req['idempotency_key'] = key
    return req


def make_refund_request(charge_id, amount_cents):
    return {'charge_id': charge_id, 'amount_cents': amount_cents}


def parse_payment_payload(raw: dict):
    req = make_payment_request(raw.get('customer_id'), raw.get('amount_cents'))
    validate_payload(req)
    return req


def validate_payload(req):
    if req['amount_cents'] <= 0:
        raise BadRequest('amount must be positive')
    if len(str(req['customer_id'])) > 64:
        raise BadRequest('customer_id too long')


def serialize_error(exc: Exception):
    return {'error': type(exc).__name__, 'message': str(exc)}


def serialize_payment(req):
    return {k: v for k, v in req.items() if v is not None}
