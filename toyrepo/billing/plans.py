"""Subscription plan catalog and price lookup."""
PLANS = {"starter": 1900, "growth": 9900, "scale": 49900}

def price_for(plan):
    """Return monthly price in cents for a plan name."""
    return PLANS[plan]
