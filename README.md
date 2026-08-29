# mimir-vs-openviking

A failure-mode demo: **flat top-k chunk retrieval vs tiered L0/L1/L2 context loading** for
agent orientation over a codebase.

[Mimir](https://github.com/ewheels44/Mimir) is my code-intelligence and RAG system. When a
Mimir-backed agent asks an orientation question ("where is rate limiting enforced and what
storage does it use?"), the router classifies the query, then retrieval returns **full text
chunks at a single granularity** — the only cheap-first paths are pre-compiled artifacts
(6 fixed, keyword-matched types) and a semantic cache (repeated queries only). For a novel
question touching a part of the repo that has no artifact, Mimir pays full-chunk tokens on
every file it surfaces.

[OpenViking](https://github.com/volcengine/OpenViking) (volcengine) takes the opposite bet:
context is a virtual filesystem (`viking://` URIs), every entry is pre-processed into three
tiers on write — **L0 abstract (~100 tokens), L1 overview (~2k tokens), L2 full content** —
and directories carry their own L0/L1, so an agent can judge relevance **before** any full
file is read. Retrieval is directory-recursive: find the highest-scoring directory, drill
down layer by layer.

This repo demonstrates the concrete cost gap that tiered loading exists to close, on a toy
codebase, with deterministic token accounting. **No LLM or API is required** — both arms are
simulated retrieval strategies whose token costs are measured, not estimated.

> Note: this repo implements OpenViking's *paradigm* (three-tier loading, directory-first
> escalation) from scratch. OpenViking itself is AGPLv3 — no code is used or linked.

## Layout

```
toyrepo/                 synthetic codebase: api/ ratelimit/ auth/ billing/ workers/ utils/
tiered_index.py          builds L0/L1/L2 tiers from toyrepo (pure Python, deterministic)
flat_baseline.py         flat top-k chunk retrieval (TF-IDF cosine over whole-file chunks)
scenario.py              runs the orientation queries through both arms, reports tokens + coverage
mimir_bridge_client.py   real-Mimir arm via mimir_bridge.py subprocess (needs local Mimir + API key)
RESULTS.md               numbers — pending the real-Mimir run
```

## The queries

Four orientation questions, each with ground-truth files, chosen because they require
**scattering** (the answer lives in 3–4 files across 2+ directories) rather than lookup:

1. Where is request rate limiting enforced, and what storage does it use?
2. How does a failed customer charge end up being retried?
3. What happens between JWT verification and the billing call on a paid endpoint?
4. Which components touch Redis, and for what?

For each arm we measure:

- **tokens loaded** — total context tokens the strategy consumes to reach an answer-ready state
- **ground-truth coverage** — fraction of the known-relevant files the strategy actually surfaced

## Running it

```bash
# offline demo — runs today, no API key
python3 scenario.py

# real Mimir arm (pending) — requires a Mimir checkout with an indexed project
export OPENROUTER_API_KEY=sk-...
python3 mimir_bridge_client.py --project /path/to/indexed/project --queries queries.json
```

Expected shape of the offline result: the tiered arm loads the L0 tree (one line per file,
~15 tokens × ~20 files) plus L1 overviews for 2–3 directories plus L2 for 2–4 files —
roughly an order of magnitude fewer tokens than loading top-3 whole-file chunks — while
matching the flat arm's ground-truth coverage. The flat arm's failure is not recall; it is
**granularity**: to be safe it must load whole chunks, and `top_k` that stays competitive on
coverage starts paying for irrelevant files too.

## Results

**Pending.** Protocol: run `scenario.py` for the simulated arms; run
`mimir_bridge_client.py` against a Mimir-indexed copy of `toyrepo/` for the real arm
(`search` action, `top_k=3`, same queries). Fill RESULTS.md with measured tokens per query,
not estimates. Mimir-side numbers will include its artifact/cache hits if any occur —
reported separately from the cold-path cost.

## What this means for Mimir

Grounded in Mimir's actual architecture (query_router.py, artifacts.py, knowledge_graph.py):

1. **Mimir has no tiered loading, and its cheap paths don't cover novel orientation.**
   The router's first two steps — artifact keyword match and semantic cache — only fire for
   *repeated or pre-compiled* question types. A first-time orientation query falls through to
   classification and retrieval, and every retrieval path returns chunk-level context at one
   granularity. A falsifiable claim: for query #4 ("which components touch Redis") indexed
   cold, `enrich_task` returns ≥2 full chunks where an L0-first pass would return one line
   per file (~15 tokens each) and escalate to L2 for exactly two files. Measure with
   `cost_metrics.jsonl` — Mimir already logs tokens per query.

2. **Mimir's knowledge graph partially mitigates, only for structural queries.** `graph_neighbors`
   can surface related files without loading them (edges: imports/calls/inherit, AST-extracted).
   But that helps only when the query names entities the AST graph knows. "Which components touch
   Redis" has no AST edge — Redis appears in docstrings and string literals. The mitigation does
   not apply, and that is testable: ask the bridge `graph_neighbors` for "redis" and observe
   the miss.

3. **The closest existing analog to L0 is Mimir's artifact system, and that suggests the fix.**
   Artifacts are pre-compiled, dependency-tracked, zero-token answers — the same "pay at write
   time, not query time" trade OpenViking makes with its L0/L1 pre-processing. But artifacts are
   curated (6 types, hand-seeded). Auto-generating an L0 line per indexed file and an L1 overview
   per directory at index time would extend Mimir's own established pattern into a tiered loading
   path, at one-time embedding/cost per file. Whether the win justifies the index-time cost is
   exactly what RESULTS.md's real-Mimir run is designed to answer.
