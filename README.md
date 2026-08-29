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

Expected shape of the offline result — and the honest headline: **at toy scale with
mechanically-derived summaries, flat top-k wins.** The flat arm reaches 100% ground-truth
coverage on q1/q3 at 486–544 tokens; the tiered arm pays 876–989 tokens and still plateaus
below 100% (its L0/L1 are keyword-matched docstring/signature summaries, not the
semantically-written summaries OpenViking generates with a VLM at write time). Both arms
plateau identically (67%) on the two scatter queries where ranking/triage misses a
ground-truth file. That is the finding: **tiered loading is not intrinsically cheaper —
its benefit is conditional on summary quality and on corpora large enough that top-k
ranking degrades.** Neither condition exists in a 16-file toy repo, and the demo is
designed to show exactly that boundary rather than pretend the paradigm always wins.

## Results

**Simulated arms: measured** (deterministic, reproducible via `python3 scenario.py`; full
tables in RESULTS.md). **Real-Mimir arm: pending** a key and an indexed project — protocol
in RESULTS.md. Mimir-side numbers will come from its own `cost_metrics.jsonl` logging, not
estimates; artifact/cache hits reported separately from cold-path cost.

## What this means for Mimir

Grounded in Mimir's actual architecture (query_router.py, artifacts.py, knowledge_graph.py):

1. **Mimir has no tiered loading, and its cheap paths don't cover novel orientation.**
   The router's first two steps — artifact keyword match and semantic cache — only fire for
   *repeated or pre-compiled* question types. A first-time orientation query falls through to
   classification and retrieval, and every retrieval path returns chunk-level context at one
   granularity. Falsifiable: for query #4 indexed cold with no matching artifact,
   `enrich_task` returns full chunks where an L0-first pass would return one line per file
   (~10–20 tokens each) and escalate only for relevant files. Measure via `cost_metrics.jsonl`
   — Mimir already logs tokens per query.

2. **But the toy result warns against importing the fix wholesale.** Flat fixed-granularity
   retrieval is *fine* at small-to-medium repo scale — Mimir's actual target. The plateau
   behavior worth testing in Mimir is at large-repo scale, where top-k over many chunks
   starts missing ground truth (both arms plateau here when triage fails — the failure is
   shared). The OpenViking question for Mimir is empirical: does Mimir's hybrid ranking
   plateau on repos ~100× this toy? That is testable with the bridge on a real repo without
   changing any Mimir code.

3. **Mimir's closest analog to L0 is its artifact system, and the artifact pattern suggests
   the conditional fix.** Artifacts are pre-compiled, dependency-tracked, zero-token answers —
   the same "pay at write time, not query time" trade OpenViking makes with L0/L1
   pre-processing. But artifacts are curated (6 types, hand-seeded), so they cover repeated
   questions only. Auto-generating an L0 line per indexed file and an L1 per directory at
   index time extends Mimir's own established pattern into a tiered path — and the toy result
   says the win, if any, must come from *semantic* summary quality at write time, not from
   tiering alone. Mechanical docstring-derived summaries measured worse than plain top-k here.
