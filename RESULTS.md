# Results — mimir-vs-openviking

**Status: PENDING.** The simulated arms below can be produced today with
`python3 scenario.py` (no API needed). The real-Mimir arm requires a Mimir
checkout with an indexed project and an embedding API key.

> Nothing in this file may be filled in from estimates. Every number must come
> from a measured run (`scenario.py` stdout, or the project's
> `.knowledge/cost_metrics.jsonl` for Mimir-side tokens).

## Simulated arms (fill from scenario.py)

| Query | flat: tokens | flat: coverage | tiered: tokens | tiered: coverage |
|-------|--------------|----------------|----------------|------------------|
| q1_ratelimit | — | — | — | — |
| q2_retry_path | — | — | — | — |
| q3_auth_to_billing | — | — | — | — |
| q4_redis | — | — | — | — |

## Real Mimir arm (fill from mimir_bridge_client.py + cost_metrics.jsonl)

| Query | files surfaced | coverage | tokens logged by Mimir | artifact/cache hit? |
|-------|----------------|----------|------------------------|---------------------|
| q1_ratelimit | — | — | — | — |
| q2_retry_path | — | — | — | — |
| q3_auth_to_billing | — | — | — | — |
| q4_redis | — | — | — | — |

## Falsifiable predictions (written before the run)

1. Simulated tiered arm loads fewer tokens than the flat arm on all four
   queries, with coverage within one ground-truth file of flat on at least
   three of four.
2. Real Mimir, cold cache and no matching artifact, surfaces at least 2 full
   chunks per query (top_k=3 default) — i.e. pays more than the L0-first cost
   on queries where the answer is discoverable from one-line summaries.
3. On q4_redis, Mimir's `graph_neighbors` returns nothing for "redis" because
   Redis appears only in docstrings/strings, not AST-extracted relationships.
