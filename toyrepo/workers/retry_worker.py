"""Background worker that retries failed charges with backoff."""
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
