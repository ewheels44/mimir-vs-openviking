"""Request/response models for the payments API."""

class PaymentRequest:
    """Inbound charge request payload."""
    def __init__(self, customer_id, amount_cents):
        self.customer_id = customer_id
        self.amount_cents = amount_cents
