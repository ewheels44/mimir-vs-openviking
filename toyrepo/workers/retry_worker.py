"""Background worker that retries failed charges with exponential backoff."""


def enqueue_retry(customer_id, amount_cents, attempts):
    QUEUE.append({'customer_id': customer_id,
        'amount_cents': amount_cents, 'attempts': attempts, 'enqueued': time.time()})
    log('retry_enqueued', customer=customer_id, attempts=attempts)


def drain():
    while QUEUE:
        job = QUEUE.pop(0)
        try:
            invoice_id = _call_provider(job['customer_id'], job['amount_cents'])
            create_invoice(job['customer_id'], invoice_id, job['amount_cents'])
        except TransientChargeError:
            job['attempts'] += 1
            if job['attempts'] <= MAX_ATTEMPTS:
                time.sleep(2 ** job['attempts'])
                QUEUE.append(job)
            else:
                dead_letter(job)


def dead_letter(job):
    DEAD_QUEUE.append(job)
    log('retry_dead_letter', customer=job['customer_id'])


def requeue_dead():
    while DEAD_QUEUE:
        job = DEAD_QUEUE.pop(0)
        job['attempts'] = 0
        QUEUE.append(job)


def queue_depth():
    return {'pending': len(QUEUE), 'dead': len(DEAD_QUEUE)}


def retry_metrics():
    attempts = [j['attempts'] for j in DEAD_QUEUE]
    if not attempts:
        return {'max': 0, 'mean': 0}
    return {'max': max(attempts), 'mean': sum(attempts) / len(attempts)}
