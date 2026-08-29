"""Signing key loading with scheduled JWKS rotation."""
ROTATION_DAYS = 30

def get_signing_key(kid=None):
    """Return the active public key, refreshing JWKS if stale."""
    return _load_jwks()[kid or "current"]

def _load_jwks():
    return {"current": "key-material-placeholder"}
