"""HTTP endpoint registry for the payments API; wires middleware, validation, and billing."""


def register_routes(app):
    for path, limit in PAID_ENDPOINTS.items():
        handler = rate_limit_and_auth(limit)(handle_charge)
        app.add_route(path, handler)
    log('routes_registered', count=len(PAID_ENDPOINTS))


def handle_charge(req: PaymentRequest):
    validate_payload(req)
    customer = lookup_customer(req.customer_id)
    if customer is None:
        raise NotFound('customer')
    invoice_id = charge_customer(req.customer_id, req.amount_cents)
    return {'invoice_id': invoice_id, 'status': 'processing'}


def validate_payload(req: PaymentRequest):
    if req.amount_cents <= 0:
        raise BadRequest('amount must be positive')
    if len(str(req.customer_id)) > 64:
        raise BadRequest('customer_id too long')


def lookup_customer(customer_id):
    cache_key = f'customer:{customer_id}'
    cached = cache_get(cache_key)
    if cached is not None:
        return cached
    row = db_fetch('customers', customer_id)
    cache_put(cache_key, row, ttl=300)
    return row


def handle_refund(req: PaymentRequest):
    charge = get_charge(req.charge_id)
    if charge is None:
        raise NotFound('charge')
    refund_id = issue_refund(charge, req.amount_cents)
    return {'refund_id': refund_id}


def health_check():
    return {'status': 'ok', 'deps': ['redis', 'payment_provider']}


def get_paid_endpoints():
    return sorted(PAID_ENDPOINTS.keys())


def register_webhooks(app):
    app.add_route('/v1/webhooks/provider', handle_webhook)
    log('webhook_registered', path='/v1/webhooks/provider')


def handle_webhook(payload):
    event = payload.get('type')
    if event == 'charge.succeeded':
        mark_paid(payload['invoice_id'])
    elif event == 'charge.failed':
        log('webhook_charge_failed', invoice=payload.get('invoice_id'))
    return {'ack': True}
