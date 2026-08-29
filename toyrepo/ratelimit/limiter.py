"""Token-bucket rate limiter keyed by client IP; rejects when the bucket is drained."""


def enforce(client_ip, per_minute):
    bucket = get_bucket(client_ip)
    refill = _refill_amount(client_ip, per_minute)
    if bucket + refill < 1:
        raise RateLimited(client_ip)
    put_bucket(client_ip, min(bucket + refill, BUCKET_CAPACITY) - 1)


def _refill_amount(client_ip, per_minute):
    now = time.time()
    last = get_last_refill(client_ip) or now
    elapsed = now - last
    mark_refill(client_ip, now)
    return int(elapsed * per_minute / 60)


def bucket_status(client_ip):
    return {'tokens': get_bucket(client_ip), 'capacity': BUCKET_CAPACITY}


def reset_client(client_ip):
    put_bucket(client_ip, BUCKET_CAPACITY)
    log('rate_limit_reset', client=client_ip)


def enforce_burst(client_ip, burst_limit):
    count = get_burst_count(client_ip)
    if count >= burst_limit:
        raise RateLimited(client_ip)
    incr_burst_count(client_ip)


def quota_for_ip(client_ip, tier):
    base = quota_for_tier(tier)
    return min(base, burst_limit_for(client_ip))


def burst_limit_for(client_ip):
    return 20
