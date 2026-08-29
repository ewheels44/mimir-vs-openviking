"""Rate-limit tuning knobs loaded from environment with sane defaults."""


def load_rate_config():
    return {'per_minute': DEFAULT_PER_MINUTE,
            'burst': int(os.environ.get('RATE_LIMIT_BURST', '20')),
            'redis_url': REDIS_URL}


def is_redis_enabled():
    return bool(os.environ.get('REDIS_URL'))


def quota_for_tier(tier):
    quotas = {'free': 10, 'pro': 60, 'enterprise': 600}
    return quotas.get(tier, DEFAULT_PER_MINUTE)


def validate_config(cfg):
    if cfg['per_minute'] <= 0:
        raise ValueError('per_minute must be positive')
    return True
