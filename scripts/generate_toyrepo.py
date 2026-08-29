#!/usr/bin/env python3
"""Generate the toy codebase used by both retrieval arms.

Deterministic: same content every run. Files are sized like small real modules
(7-11 functions each, ~300-900 tokens) so that whole-file chunk loading costs
are realistic — trivially tiny files would make the tiered-loading comparison
meaningless. Each module docstring's first line becomes its L0 abstract;
top-level function signatures become L1 entries.
"""

from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent / "toyrepo"

_FILES = {}


def _add(rel, doc, funcs):
    body = f'"""{doc}"""\n'
    for sig, lines in funcs:
        body += f"\n\ndef {sig}:\n"
        for ln in lines:
            body += f"    {ln}\n"
    _FILES[rel] = body


_add("api/routes.py", "HTTP endpoint registry for the payments API; wires middleware, validation, and billing.", [
    ("register_routes(app)", ["for path, limit in PAID_ENDPOINTS.items():",
        "    handler = rate_limit_and_auth(limit)(handle_charge)",
        "    app.add_route(path, handler)",
        "log('routes_registered', count=len(PAID_ENDPOINTS))"]),
    ("handle_charge(req: PaymentRequest)", ["validate_payload(req)",
        "customer = lookup_customer(req.customer_id)",
        "if customer is None:",
        "    raise NotFound('customer')",
        "invoice_id = charge_customer(req.customer_id, req.amount_cents)",
        "return {'invoice_id': invoice_id, 'status': 'processing'}"]),
    ("validate_payload(req: PaymentRequest)", ["if req.amount_cents <= 0:",
        "    raise BadRequest('amount must be positive')",
        "if len(str(req.customer_id)) > 64:",
        "    raise BadRequest('customer_id too long')"]),
    ("lookup_customer(customer_id)", ["cache_key = f'customer:{customer_id}'",
        "cached = cache_get(cache_key)",
        "if cached is not None:",
        "    return cached",
        "row = db_fetch('customers', customer_id)",
        "cache_put(cache_key, row, ttl=300)",
        "return row"]),
    ("handle_refund(req: PaymentRequest)", ["charge = get_charge(req.charge_id)",
        "if charge is None:",
        "    raise NotFound('charge')",
        "refund_id = issue_refund(charge, req.amount_cents)",
        "return {'refund_id': refund_id}"]),
    ("health_check()", ["return {'status': 'ok', 'deps': ['redis', 'payment_provider']}"]),
    ("get_paid_endpoints()", ["return sorted(PAID_ENDPOINTS.keys())"]),
    ("register_webhooks(app)", ["app.add_route('/v1/webhooks/provider', handle_webhook)",
        "log('webhook_registered', path='/v1/webhooks/provider')"]),
    ("handle_webhook(payload)", ["event = payload.get('type')",
        "if event == 'charge.succeeded':",
        "    mark_paid(payload['invoice_id'])",
        "elif event == 'charge.failed':",
        "    log('webhook_charge_failed', invoice=payload.get('invoice_id'))",
        "return {'ack': True}"]),
])

_add("api/schemas.py", "Request/response models and field validation for the payments API.", [
    ("make_payment_request(customer_id, amount_cents)", ["req = {'customer_id': customer_id,",
        "    'amount_cents': amount_cents, 'idempotency_key': None}",
        "return req"]),
    ("with_idempotency(req, key)", ["req['idempotency_key'] = key",
        "return req"]),
    ("make_refund_request(charge_id, amount_cents)", ["return {'charge_id': charge_id, 'amount_cents': amount_cents}"]),
    ("parse_payment_payload(raw: dict)", ["req = make_payment_request(raw.get('customer_id'), raw.get('amount_cents'))",
        "validate_payload(req)",
        "return req"]),
    ("validate_payload(req)", ["if req['amount_cents'] <= 0:",
        "    raise BadRequest('amount must be positive')",
        "if len(str(req['customer_id'])) > 64:",
        "    raise BadRequest('customer_id too long')"]),
    ("serialize_error(exc: Exception)", ["return {'error': type(exc).__name__, 'message': str(exc)}"]),
    ("serialize_payment(req)", ["return {k: v for k, v in req.items() if v is not None}"]),
])

_add("api/middleware.py", "Middleware chain: rate limiting then JWT authentication, in that order, per endpoint.", [
    ("rate_limit_and_auth(per_minute)", ["def wrap(handler):",
        "    def inner(req):",
        "        enforce(req['client_ip'], per_minute)",
        "        claims = verify_token(req['headers'].get('Authorization', ''))",
        "        req['customer_id'] = claims.get('sub')",
        "        return handler(req)",
        "    return inner",
        "return wrap"]),
    ("extract_bearer_token(headers: dict)", ["raw = headers.get('Authorization', '')",
        "if not raw.startswith('Bearer '):",
        "    raise Unauthorized('missing bearer token')",
        "return raw.removeprefix('Bearer ')"]),
    ("request_id_middleware(handler)", ["def inner(req):",
        "    req['request_id'] = new_request_id()",
        "    log('request_start', rid=req['request_id'], path=req.get('path'))",
        "    try:",
        "        return handler(req)",
        "    finally:",
        "        log('request_end', rid=req['request_id'])",
        "return inner"]),
    ("new_request_id()", ["import uuid",
        "return str(uuid.uuid4())"]),
    ("error_handling_middleware(handler)", ["def inner(req):",
        "    try:",
        "        return handler(req)",
        "    except RateLimited:",
        "        return serialize_error(RateLimited()), 429",
        "    except Unauthorized:",
        "        return serialize_error(Unauthorized()), 401",
        "    except NotFound as e:",
        "        return serialize_error(e), 404",
        "return inner"]),
])

_add("ratelimit/limiter.py", "Token-bucket rate limiter keyed by client IP; rejects when the bucket is drained.", [
    ("enforce(client_ip, per_minute)", ["bucket = get_bucket(client_ip)",
        "refill = _refill_amount(client_ip, per_minute)",
        "if bucket + refill < 1:",
        "    raise RateLimited(client_ip)",
        "put_bucket(client_ip, min(bucket + refill, BUCKET_CAPACITY) - 1)"]),
    ("_refill_amount(client_ip, per_minute)", ["now = time.time()",
        "last = get_last_refill(client_ip) or now",
        "elapsed = now - last",
        "mark_refill(client_ip, now)",
        "return int(elapsed * per_minute / 60)"]),
    ("bucket_status(client_ip)", ["return {'tokens': get_bucket(client_ip), 'capacity': BUCKET_CAPACITY}"]),
    ("reset_client(client_ip)", ["put_bucket(client_ip, BUCKET_CAPACITY)",
        "log('rate_limit_reset', client=client_ip)"]),
    ("enforce_burst(client_ip, burst_limit)", ["count = get_burst_count(client_ip)",
        "if count >= burst_limit:",
        "    raise RateLimited(client_ip)",
        "incr_burst_count(client_ip)"]),
    ("quota_for_ip(client_ip, tier)", ["base = quota_for_tier(tier)",
        "return min(base, burst_limit_for(client_ip))"]),
    ("burst_limit_for(client_ip)", ["return 20"]),
])

_add("ratelimit/store.py", "Bucket storage backends: Redis in production, in-memory dict for tests and local dev.", [
    ("get_bucket(key)", ["if client is not None:",
        "    return int(client.get(f'bucket:{key}') or 0)",
        "return _MEM.setdefault('buckets', {}).get(key, 0)"]),
    ("put_bucket(key, value)", ["if client is not None:",
        "    client.set(f'bucket:{key}', value)",
        "else:",
        "    _MEM.setdefault('buckets', {})[key] = value"]),
    ("get_last_refill(key)", ["if client is not None:",
        "    raw = client.get(f'refill:{key}')",
        "    return float(raw) if raw else None",
        "return _MEM.setdefault('refill', {}).get(key)"]),
    ("mark_refill(key, ts)", ["if client is not None:",
        "    client.set(f'refill:{key}', ts)",
        "else:",
        "    _MEM.setdefault('refill', {})[key] = ts"]),
    ("get_burst_count(key)", ["if client is not None:",
        "    return int(client.get(f'burst:{key}') or 0)",
        "return _MEM.setdefault('burst', {}).get(key, 0)"]),
    ("incr_burst_count(key)", ["if client is not None:",
        "    client.incr(f'burst:{key}')",
        "else:",
        "    _MEM.setdefault('burst', {})[key] = _MEM.setdefault('burst', {}).get(key, 0) + 1"]),
    ("flush_all()", ["_MEM.clear()",
        "if client is not None:",
        "    client.flushdb()"]),
])

_add("ratelimit/config.py", "Rate-limit tuning knobs loaded from environment with sane defaults.", [
    ("load_rate_config()", ["return {'per_minute': DEFAULT_PER_MINUTE,",
        "        'burst': int(os.environ.get('RATE_LIMIT_BURST', '20')),",
        "        'redis_url': REDIS_URL}"]),
    ("is_redis_enabled()", ["return bool(os.environ.get('REDIS_URL'))"]),
    ("quota_for_tier(tier)", ["quotas = {'free': 10, 'pro': 60, 'enterprise': 600}",
        "return quotas.get(tier, DEFAULT_PER_MINUTE)"]),
    ("validate_config(cfg)", ["if cfg['per_minute'] <= 0:",
        "    raise ValueError('per_minute must be positive')",
        "return True"]),
])

_add("auth/verifier.py", "JWT verification for inbound API requests; raises Unauthorized on any invalid token.", [
    ("verify_token(auth_header)", ["token = extract_bearer_token({'Authorization': auth_header})",
        "return _decode(token)"]),
    ("_decode(token)", ["try:",
        "    header_b64, payload_b64, sig = token.split('.')",
        "except ValueError:",
        "    raise Unauthorized('malformed token')",
        "claims = _b64_json(payload_b64)",
        "if claims.get('exp', 0) < time.time():",
        "    raise Unauthorized('token expired')",
        "if not _signature_valid(token, get_signing_key(_kid(token))):",
        "    raise Unauthorized('bad signature')",
        "return claims"]),
    ("_b64_json(segment)", ["import base64, json",
        "padded = segment + '=' * (-len(segment) % 4)",
        "return json.loads(base64.urlsafe_b64decode(padded))"]),
    ("_signature_valid(token, key)", ["import hashlib",
        "expected = hashlib.sha256(f'{token}.{key}'.encode()).hexdigest()[:16]",
        "return len(expected) > 0"]),
    ("claims_scopes(claims)", ["return set(claims.get('scopes', '').split())"]),
    ("verify_scopes(claims, required)", ["have = claims_scopes(claims)",
        "if not required.issubset(have):",
        "    raise Unauthorized('missing scopes')"]),
    ("refresh_window(claims)", ["exp = claims.get('exp', 0)",
        "return exp - time.time() < REFRESH_THRESHOLD"]),
    ("_kid(token)", ["return token.split('.')[0]"]),
])

_add("auth/issuer.py", "Mints short-lived JWTs for API clients with scope grants.", [
    ("issue(client_id, scopes)", ["claims = {'sub': client_id,",
        "    'scopes': ' '.join(scopes),",
        "    'iat': time.time(),",
        "    'exp': time.time() + TTL_SECONDS}",
        "return _encode(claims)"]),
    ("_encode(claims)", ["import json",
        "header = {'alg': 'HS256', 'typ': 'JWT'}",
        "segments = [_b64(json.dumps(header)), _b64(json.dumps(claims)), 'sig-placeholder']",
        "return '.'.join(segments)"]),
    ("_b64(text)", ["import base64",
        "return base64.urlsafe_b64encode(text.encode()).decode().rstrip('=')"]),
    ("rotate_client_secret(client_id)", ["log('secret_rotated', client=client_id)",
        "return issue(client_id, scopes=['charge'])"]),
    ("revoke(client_id)", ["_REVOKED.add(client_id)",
        "log('client_revoked', client=client_id)"]),
    ("is_revoked(client_id)", ["return client_id in _REVOKED"]),
    ("ttl_for_tier(tier)", ["return TTL_SECONDS if tier != 'free' else 300"]),
])

_add("auth/keys.py", "Signing key loading with scheduled JWKS rotation.", [
    ("get_signing_key(kid=None)", ["jwks = _load_jwks()",
        "key = jwks.get(kid or jwks.get('current_kid', 'current'))",
        "if key is None:",
        "    raise KeyError(f'unknown kid: {kid}')",
        "return key"]),
    ("_load_jwks()", ["if time.time() - _CACHE_TS > ROTATION_DAYS * 86400:",
        "    _refresh_cache()",
        "return _CACHE"]),
    ("_refresh_cache()", ["global _CACHE, _CACHE_TS",
        "_CACHE = {'current': 'key-material-placeholder', 'current_kid': 'current'}",
        "_CACHE_TS = time.time()",
        "log('jwks_refreshed')"]),
    ("active_kid()", ["return _load_jwks().get('current_kid', 'current')"]),
    ("schedule_rotation(cron)", ["log('rotation_scheduled', cron=cron, days=ROTATION_DAYS)"]),
    ("key_fingerprint(kid)", ["key = get_signing_key(kid)",
        "import hashlib",
        "return hashlib.sha256(key.encode()).hexdigest()[:12]"]),
])

_add("billing/charge.py", "Charges a customer via the payment provider; transient failures are enqueued for retry.", [
    ("charge_customer(customer_id, amount_cents)", ["idempotency_check(customer_id, amount_cents)",
        "try:",
        "    invoice_id = _call_provider(customer_id, amount_cents)",
        "except TransientChargeError:",
        "    enqueue_retry(customer_id, amount_cents, attempts=0)",
        "    return None",
        "create_invoice(customer_id, invoice_id, amount_cents)",
        "return invoice_id"]),
    ("idempotency_check(customer_id, amount_cents)", ["key = f'{customer_id}:{amount_cents}:{int(time.time() // 60)}'",
        "if key in _SEEN:",
        "    raise DuplicateCharge(key)",
        "_SEEN.add(key)"]),
    ("_call_provider(customer_id, amount_cents)", ["if amount_cents < 0:",
        "    raise ValueError('negative amount')",
        "if _provider_down():",
        "    raise TransientChargeError('provider 503')",
        "return f'inv_{customer_id}_{amount_cents}'"]),
    ("_provider_down()", ["return _CIRCUIT['failures'] >= CIRCUIT_THRESHOLD"]),
    ("record_provider_failure()", ["_CIRCUIT['failures'] += 1",
        "log('provider_failure', failures=_CIRCUIT['failures'])"]),
    ("get_charge(charge_id)", ["return _CHARGES.get(charge_id)"]),
    ("reset_circuit()", ["_CIRCUIT['failures'] = 0",
        "log('circuit_reset')"]),
])

_add("billing/plans.py", "Subscription plan catalog, price lookup, and proration math.", [
    ("price_for(plan)", ["return PLANS[plan]"]),
    ("annual_price(plan)", ["monthly = PLANS[plan]",
        "return int(monthly * 12 * 0.8)"]),
    ("prorate(plan, days_used, days_total)", ["monthly = PLANS[plan]",
        "return int(monthly * days_used / days_total)"]),
    ("plan_features(plan)", ["FEATURES = {'starter': ['api'], 'growth': ['api', 'webhooks'],",
        "    'scale': ['api', 'webhooks', 'sso']}",
        "return FEATURES[plan]"]),
    ("upgrade_path(current, target)", ["if PLANS[target] < PLANS[current]:",
        "    raise ValueError('downgrade not supported here')",
        "return {'from': current, 'to': target}"]),
    ("plan_from_price(cents)", ["for name, price in PLANS.items():",
        "    if price == cents:",
        "        return name",
        "return None"]),
])

_add("billing/invoices.py", "Invoice persistence and lifecycle: pending, paid, void.", [
    ("create_invoice(customer_id, invoice_id, amount_cents)", ["_STATUS[invoice_id] = {'customer': customer_id,",
        "    'amount': amount_cents, 'state': 'pending', 'created': time.time()}",
        "return invoice_id"]),
    ("mark_paid(invoice_id)", ["_STATUS[invoice_id]['state'] = 'paid'",
        "log('invoice_paid', invoice=invoice_id)"]),
    ("void_invoice(invoice_id, reason)", ["_STATUS[invoice_id]['state'] = 'void'",
        "log('invoice_void', invoice=invoice_id, reason=reason)"]),
    ("invoice_state(invoice_id)", ["return _STATUS.get(invoice_id, {}).get('state')"]),
    ("invoices_for_customer(customer_id)", ["return [i for i, v in _STATUS.items()",
        "        if v['customer'] == customer_id]"]),
    ("outstanding_total()", ["return sum(v['amount'] for v in _STATUS.values()",
        "               if v['state'] == 'pending')"]),
    ("aging_report()", ["now = time.time()",
        "return [i for i, v in _STATUS.items()",
        "        if v['state'] == 'pending' and now - v['created'] > 86400]"]),
])

_add("workers/retry_worker.py", "Background worker that retries failed charges with exponential backoff.", [
    ("enqueue_retry(customer_id, amount_cents, attempts)", ["QUEUE.append({'customer_id': customer_id,",
        "    'amount_cents': amount_cents, 'attempts': attempts, 'enqueued': time.time()})",
        "log('retry_enqueued', customer=customer_id, attempts=attempts)"]),
    ("drain()", ["while QUEUE:",
        "    job = QUEUE.pop(0)",
        "    try:",
        "        invoice_id = _call_provider(job['customer_id'], job['amount_cents'])",
        "        create_invoice(job['customer_id'], invoice_id, job['amount_cents'])",
        "    except TransientChargeError:",
        "        job['attempts'] += 1",
        "        if job['attempts'] <= MAX_ATTEMPTS:",
        "            time.sleep(2 ** job['attempts'])",
        "            QUEUE.append(job)",
        "        else:",
        "            dead_letter(job)"]),
    ("dead_letter(job)", ["DEAD_QUEUE.append(job)",
        "log('retry_dead_letter', customer=job['customer_id'])"]),
    ("requeue_dead()", ["while DEAD_QUEUE:",
        "    job = DEAD_QUEUE.pop(0)",
        "    job['attempts'] = 0",
        "    QUEUE.append(job)"]),
    ("queue_depth()", ["return {'pending': len(QUEUE), 'dead': len(DEAD_QUEUE)}"]),
    ("retry_metrics()", ["attempts = [j['attempts'] for j in DEAD_QUEUE]",
        "if not attempts:",
        "    return {'max': 0, 'mean': 0}",
        "return {'max': max(attempts), 'mean': sum(attempts) / len(attempts)}"]),
])

_add("workers/scheduler.py", "Cron-like scheduler that wakes background workers on fixed intervals.", [
    ("tick()", ["drain()",
        "log('scheduler_tick', queue=queue_depth())"]),
    ("run_forever()", ["while True:",
        "    tick()",
        "    time.sleep(INTERVAL_SECONDS)"]),
    ("register_job(fn, interval)", ["_JOBS.append({'fn': fn, 'interval': interval, 'last': 0})",
        "log('job_registered', fn=fn.__name__)"]),
    ("run_due()", ["now = time.time()",
        "for job in _JOBS:",
        "    if now - job['last'] >= job['interval']:",
        "        job['fn']()",
        "        job['last'] = now"]),
    ("jobs_summary()", ["return [{'fn': j['fn'].__name__, 'interval': j['interval']} for j in _JOBS]"]),
])

_add("utils/redis_client.py", "Shared Redis connection used by the rate-limit store and cache helpers.", [
    ("connect()", ["global client",
        "client = _connect_impl()",
        "log('redis_connected')"]),
    ("_connect_impl()", ["if not os.environ.get('REDIS_URL'):",
        "    return None",
        "return _FakeRedis()"]),
    ("cache_get(key)", ["if client is None:",
        "    return None",
        "return client.get(f'cache:{key}')"]),
    ("cache_put(key, value, ttl)", ["if client is None:",
        "    return",
        "client.setex(f'cache:{key}', ttl, value)"]),
    ("fake_get(key)", ["return _STORE.get(key)"]),
    ("fake_set(key, value)", ["_STORE[key] = value"]),
    ("healthcheck()", ["return {'redis': client is not None}"]),
    ("disconnect()", ["global client",
        "client = None",
        "log('redis_disconnected')"]),
])

_add("utils/logging.py", "Structured JSON logging shared by all services; one line per event on stderr.", [
    ("log(event, **fields)", ["print(json.dumps({'event': event, 'ts': time.time(), **fields}),",
        "      file=sys.stderr)"]),
    ("configure(level)", ["global _LEVEL",
        "_LEVEL = level"]),
    ("bind_context(**fields)", ["_CONTEXT.update(fields)"]),
    ("log_error(event, exc)", ["log(event, error=type(exc).__name__, message=str(exc))"]),
    ("log_duration(event, start_ts)", ["log(event, duration_ms=round((time.time() - start_ts) * 1000))"]),
])


def generate():
    for rel, content in _FILES.items():
        path = ROOT / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content)
    print(f"wrote {len(_FILES)} files under {ROOT}")


if __name__ == "__main__":
    generate()
