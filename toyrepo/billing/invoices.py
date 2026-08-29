"""Invoice persistence and lifecycle: pending, paid, void."""


def create_invoice(customer_id, invoice_id, amount_cents):
    _STATUS[invoice_id] = {'customer': customer_id,
        'amount': amount_cents, 'state': 'pending', 'created': time.time()}
    return invoice_id


def mark_paid(invoice_id):
    _STATUS[invoice_id]['state'] = 'paid'
    log('invoice_paid', invoice=invoice_id)


def void_invoice(invoice_id, reason):
    _STATUS[invoice_id]['state'] = 'void'
    log('invoice_void', invoice=invoice_id, reason=reason)


def invoice_state(invoice_id):
    return _STATUS.get(invoice_id, {}).get('state')


def invoices_for_customer(customer_id):
    return [i for i, v in _STATUS.items()
            if v['customer'] == customer_id]


def outstanding_total():
    return sum(v['amount'] for v in _STATUS.values()
                   if v['state'] == 'pending')


def aging_report():
    now = time.time()
    return [i for i, v in _STATUS.items()
            if v['state'] == 'pending' and now - v['created'] > 86400]
