"""Cron-like scheduler that wakes background workers on fixed intervals."""


def tick():
    drain()
    log('scheduler_tick', queue=queue_depth())


def run_forever():
    while True:
        tick()
        time.sleep(INTERVAL_SECONDS)


def register_job(fn, interval):
    _JOBS.append({'fn': fn, 'interval': interval, 'last': 0})
    log('job_registered', fn=fn.__name__)


def run_due():
    now = time.time()
    for job in _JOBS:
        if now - job['last'] >= job['interval']:
            job['fn']()
            job['last'] = now


def jobs_summary():
    return [{'fn': j['fn'].__name__, 'interval': j['interval']} for j in _JOBS]
