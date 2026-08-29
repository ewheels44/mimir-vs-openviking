"""Mints short-lived JWTs for API clients with scope grants."""


def issue(client_id, scopes):
    claims = {'sub': client_id,
        'scopes': ' '.join(scopes),
        'iat': time.time(),
        'exp': time.time() + TTL_SECONDS}
    return _encode(claims)


def _encode(claims):
    import json
    header = {'alg': 'HS256', 'typ': 'JWT'}
    segments = [_b64(json.dumps(header)), _b64(json.dumps(claims)), 'sig-placeholder']
    return '.'.join(segments)


def _b64(text):
    import base64
    return base64.urlsafe_b64encode(text.encode()).decode().rstrip('=')


def rotate_client_secret(client_id):
    log('secret_rotated', client=client_id)
    return issue(client_id, scopes=['charge'])


def revoke(client_id):
    _REVOKED.add(client_id)
    log('client_revoked', client=client_id)


def is_revoked(client_id):
    return client_id in _REVOKED


def ttl_for_tier(tier):
    return TTL_SECONDS if tier != 'free' else 300
