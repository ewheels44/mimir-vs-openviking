"""Bucket storage backends: Redis in production, in-memory dict for tests and local dev."""


def get_bucket(key):
    if client is not None:
        return int(client.get(f'bucket:{key}') or 0)
    return _MEM.setdefault('buckets', {}).get(key, 0)


def put_bucket(key, value):
    if client is not None:
        client.set(f'bucket:{key}', value)
    else:
        _MEM.setdefault('buckets', {})[key] = value


def get_last_refill(key):
    if client is not None:
        raw = client.get(f'refill:{key}')
        return float(raw) if raw else None
    return _MEM.setdefault('refill', {}).get(key)


def mark_refill(key, ts):
    if client is not None:
        client.set(f'refill:{key}', ts)
    else:
        _MEM.setdefault('refill', {})[key] = ts


def get_burst_count(key):
    if client is not None:
        return int(client.get(f'burst:{key}') or 0)
    return _MEM.setdefault('burst', {}).get(key, 0)


def incr_burst_count(key):
    if client is not None:
        client.incr(f'burst:{key}')
    else:
        _MEM.setdefault('burst', {})[key] = _MEM.setdefault('burst', {}).get(key, 0) + 1


def flush_all():
    _MEM.clear()
    if client is not None:
        client.flushdb()
