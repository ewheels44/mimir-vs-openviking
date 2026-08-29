"""Subscription plan catalog, price lookup, and proration math."""


def price_for(plan):
    return PLANS[plan]


def annual_price(plan):
    monthly = PLANS[plan]
    return int(monthly * 12 * 0.8)


def prorate(plan, days_used, days_total):
    monthly = PLANS[plan]
    return int(monthly * days_used / days_total)


def plan_features(plan):
    FEATURES = {'starter': ['api'], 'growth': ['api', 'webhooks'],
        'scale': ['api', 'webhooks', 'sso']}
    return FEATURES[plan]


def upgrade_path(current, target):
    if PLANS[target] < PLANS[current]:
        raise ValueError('downgrade not supported here')
    return {'from': current, 'to': target}


def plan_from_price(cents):
    for name, price in PLANS.items():
        if price == cents:
            return name
    return None
