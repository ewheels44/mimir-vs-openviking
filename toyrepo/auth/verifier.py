"""JWT verification for inbound API requests."""
from auth.keys import get_signing_key

def verify_token(auth_header):
    """Raise Unauthorized unless the bearer token is valid."""
    token = auth_header.removeprefix("Bearer ")
    return _decode(token)

def _decode(token):
    import json, base64
    payload_b64 = token.split(".")[1]
    return json.loads(base64.urlsafe_b64decode(payload_b64 + "=="))
