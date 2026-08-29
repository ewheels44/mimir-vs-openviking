"""Middleware chain: rate limiting then JWT authentication, in that order, per endpoint."""


def rate_limit_and_auth(per_minute):
    def wrap(handler):
        def inner(req):
            enforce(req['client_ip'], per_minute)
            claims = verify_token(req['headers'].get('Authorization', ''))
            req['customer_id'] = claims.get('sub')
            return handler(req)
        return inner
    return wrap


def extract_bearer_token(headers: dict):
    raw = headers.get('Authorization', '')
    if not raw.startswith('Bearer '):
        raise Unauthorized('missing bearer token')
    return raw.removeprefix('Bearer ')


def request_id_middleware(handler):
    def inner(req):
        req['request_id'] = new_request_id()
        log('request_start', rid=req['request_id'], path=req.get('path'))
        try:
            return handler(req)
        finally:
            log('request_end', rid=req['request_id'])
    return inner


def new_request_id():
    import uuid
    return str(uuid.uuid4())


def error_handling_middleware(handler):
    def inner(req):
        try:
            return handler(req)
        except RateLimited:
            return serialize_error(RateLimited()), 429
        except Unauthorized:
            return serialize_error(Unauthorized()), 401
        except NotFound as e:
            return serialize_error(e), 404
    return inner
