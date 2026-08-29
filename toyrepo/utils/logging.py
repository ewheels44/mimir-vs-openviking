"""Structured logging setup shared by all services."""
import json, sys

def log(event, **fields):
    """Emit one JSON log line to stdout."""
    print(json.dumps({"event": event, **fields}), file=sys.stderr)
