"""Rate-limit tuning knobs loaded from environment."""
import os

DEFAULT_PER_MINUTE = int(os.environ.get("RATE_LIMIT_PER_MINUTE", "60"))
REDIS_URL = os.environ.get("REDIS_URL", "redis://localhost:6379/0")
