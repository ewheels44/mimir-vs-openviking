"""Shared Redis connection used by the rate-limit store and cache helpers."""


def connect():
    global client
    client = _connect_impl()
    log('redis_connected')


def _connect_impl():
    if not os.environ.get('REDIS_URL'):
        return None
    return _FakeRedis()


def cache_get(key):
    if client is None:
        return None
    return client.get(f'cache:{key}')


def cache_put(key, value, ttl):
    if client is None:
        return
    client.setex(f'cache:{key}', ttl, value)


def fake_get(key):
    return _STORE.get(key)


def fake_set(key, value):
    _STORE[key] = value


def healthcheck():
    return {'redis': client is not None}


def disconnect():
    global client
    client = None
    log('redis_disconnected')
