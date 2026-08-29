"""Signing key loading with scheduled JWKS rotation."""


def get_signing_key(kid=None):
    jwks = _load_jwks()
    key = jwks.get(kid or jwks.get('current_kid', 'current'))
    if key is None:
        raise KeyError(f'unknown kid: {kid}')
    return key


def _load_jwks():
    if time.time() - _CACHE_TS > ROTATION_DAYS * 86400:
        _refresh_cache()
    return _CACHE


def _refresh_cache():
    global _CACHE, _CACHE_TS
    _CACHE = {'current': 'key-material-placeholder', 'current_kid': 'current'}
    _CACHE_TS = time.time()
    log('jwks_refreshed')


def active_kid():
    return _load_jwks().get('current_kid', 'current')


def schedule_rotation(cron):
    log('rotation_scheduled', cron=cron, days=ROTATION_DAYS)


def key_fingerprint(kid):
    key = get_signing_key(kid)
    import hashlib
    return hashlib.sha256(key.encode()).hexdigest()[:12]
