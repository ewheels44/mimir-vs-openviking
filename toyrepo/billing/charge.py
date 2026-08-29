"""Charges a customer and enqueues retries on transient failure."""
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
