# Results — mimir-vs-openviking

**Status: simulated arms measured below (deterministic, reproducible with
`python3 scenario.py` — no API needed). Real-Mimir arm pending a key and an
indexed project.**

> Nothing in this file may be filled in from estimates. Every number comes from
> a measured run: `scenario.py` stdout, or the target project's
> `.knowledge/cost_metrics.jsonl` for Mimir-side tokens.

## Simulated arms (measured 2026-08-28, deterministic)

Tier sizes for this toy repo: L0 = 22 entries / 190 tokens, L1 = 6 dirs / 280
tokens, L2 = 16 files / 1423 tokens. Flat arm sweeps k=1..6 (whole-file
chunks); tiered arm escalates while keyword relevance > 0 (L2 cap 5 files).

| Query | flat: min tokens to 100% cov | tiered: tokens | tiered: cov |
|-------|------------------------------|----------------|-------------|
| q1_ratelimit | 486 (k=5) | 876 | 100% |
| q2_retry_path | never (plateaus 67% at any k) | 468 | 67% |
| q3_auth_to_billing | 544 (k=5) | 989 | 75% |
| q4_redis | never (plateaus 67% at any k) | 952 | 67% |

**Reading:** at 16 files with mechanical docstring/signature summaries, flat
top-k is strictly cheaper at equal or better coverage (q1, q3), and both
strategies plateau identically on the scatter queries whose ground-truth files
share no keywords with the query (q2, q4). The token-savings claim for tiered
loading does not survive naive simulation at small scale — it is conditional
on (a) semantic summary quality at write time and (b) corpora large enough
that top-k ranking degrades. That conditional statement is the finding.

## Real Mimir arm (fill from mimir_bridge_client.py + cost_metrics.jsonl)

Setup: `cd toyrepo && mimir init` equivalent per README, index, then per query:

```bash
echo '{"action":"search","params":{"query":"<query>","top_k":3}}' \
  | python3 /path/to/Mimir/mimir_bridge.py   # PROJECT_ROOT=toyrepo
```

| Query | files surfaced | coverage | tokens logged by Mimir | artifact/cache hit? |
|-------|----------------|----------|------------------------|---------------------|
| q1_ratelimit | — | — | — | — |
| q2_retry_path | — | — | — | — |
| q3_auth_to_billing | — | — | — | — |
| q4_redis | — | — | — | — |

Also record separately: `graph_neighbors` response for the query term "redis"
(prediction: empty — Redis appears only in docstrings/strings, not in
AST-extracted import/call/inherit edges).

## Falsifiable predictions (written before the run)

1. Real Mimir, cold cache and no matching artifact, surfaces ≥2 full chunks
   per query at top_k=3 — paying more than an L0-first cost on queries where
   the answer is discoverable from one-line summaries.
2. Mimir's `graph_neighbors` returns nothing for "redis".
3. Mimir's logged tokens per query exceed the flat arm's k=1 cost but beat
   its k=6 cost on these queries (its chunks are sub-file, unlike this
   baseline's whole-file chunks).
