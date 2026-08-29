"""Structured JSON logging shared by all services; one line per event on stderr."""


def log(event, **fields):
    print(json.dumps({'event': event, 'ts': time.time(), **fields}),
          file=sys.stderr)


def configure(level):
    global _LEVEL
    _LEVEL = level


def bind_context(**fields):
    _CONTEXT.update(fields)


def log_error(event, exc):
    log(event, error=type(exc).__name__, message=str(exc))


def log_duration(event, start_ts):
    log(event, duration_ms=round((time.time() - start_ts) * 1000))
