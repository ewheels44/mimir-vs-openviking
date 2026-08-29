"""Charges a customer via the payment provider; transient failures are enqueued for retry."""


def charge_customer(customer_id, amount_cents):
    idempotency_check(customer_id, amount_cents)
    try:
        invoice_id = _call_provider(customer_id, amount_cents)
    except TransientChargeError:
        enqueue_retry(customer_id, amount_cents, attempts=0)
        return None
    create_invoice(customer_id, invoice_id, amount_cents)
    return invoice_id


def idempotency_check(customer_id, amount_cents):
    key = f'{customer_id}:{amount_cents}:{int(time.time() // 60)}'
    if key in _SEEN:
        raise DuplicateCharge(key)
    _SEEN.add(key)


def _call_provider(customer_id, amount_cents):
    if amount_cents < 0:
        raise ValueError('negative amount')
    if _provider_down():
        raise TransientChargeError('provider 503')
    return f'inv_{customer_id}_{amount_cents}'


def _provider_down():
    return _CIRCUIT['failures'] >= CIRCUIT_THRESHOLD


def record_provider_failure():
    _CIRCUIT['failures'] += 1
    log('provider_failure', failures=_CIRCUIT['failures'])


def get_charge(charge_id):
    return _CHARGES.get(charge_id)


def reset_circuit():
    _CIRCUIT['failures'] = 0
    log('circuit_reset')
