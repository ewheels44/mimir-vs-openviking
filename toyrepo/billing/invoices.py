"""Invoice persistence and status tracking."""
_STATUS = {}

def create_invoice(customer_id, invoice_id, amount_cents):
    """Record a new invoice in the pending state."""
    _STATUS[invoice_id] = {"customer": customer_id, "amount": amount_cents, "state": "pending"}
    return invoice_id

def mark_paid(invoice_id):
    """Transition an invoice to the paid state."""
    _STATUS[invoice_id]["state"] = "paid"
