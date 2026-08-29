#!/usr/bin/env python3
"""Run the orientation scenario through both simulated arms and report the
tokens-vs-coverage frontier.

Arm 1 (flat)   : TF-IDF top-k whole-file chunks, swept over k=1..6 — Mimir's
                 retrieval *shape* (fixed granularity, similarity ranking,
                 top-k full-text loads).
Arm 2 (tiered) : L0 tree walk -> L1 overviews of top-2 directories -> L2 of
                 top-2 files, mirroring OpenViking's directory-recursive
                 escalation.

The honest comparison is not "who loads fewer tokens" in isolation — the flat
arm can always load less by taking k=1. It is: **for a given ground-truth
coverage target, how many context tokens does each strategy spend**, and how
much does each spend when it reaches full coverage. Deterministic, offline.
"""

import json
from pathlib import Path

from flat_baseline import _tfidf_matrix, load_chunks, search
from tiered_index import build

HERE = Path(__file__).resolve().parent


def run_flat(query: str, k: int) -> dict:
    chunks = load_chunks()
    weights = _tfidf_matrix(chunks)
    hits = search(chunks, weights, query, k)
    return {"files_surfaced": [h["uri"] for h in hits],
            "tokens_loaded": sum(h["tokens"] for h in hits)}


def run_tiered(query: str, tiers: dict) -> dict:
    import re

    def score(text: str) -> float:
        q = set(re.findall(r"[a-z0-9_]+", query.lower()))
        t = set(re.findall(r"[a-z0-9_]+", text.lower()))
        return len(q & t) / (len(q) or 1)

    tokens = sum(len(v.split()) for v in tiers["l0"].values())
    loaded = {"l0": len(tiers["l0"]), "l1": [], "l2": []}

    dir_scores = sorted(((score(tiers["l1"][d]), d) for d in tiers["l1"]), reverse=True)
    for s, d in dir_scores:
        if s == 0:
            break
        loaded["l1"].append(d)
        tokens += len(tiers["l1"][d].split())

    file_scores = []
    for d in loaded["l1"]:
        for line in tiers["l1"][d].splitlines():
            uri = f"{d}/{line.split(':')[0]}"
            file_scores.append((score(line), uri))
    for s, uri in sorted(file_scores, reverse=True):
        if s == 0 or len(loaded["l2"]) >= 5:
            break
        loaded["l2"].append(uri)
        tokens += len(tiers["l2"][uri].split())

    return {"files_surfaced": loaded["l2"], "tokens_loaded": tokens}


def main() -> None:
    queries = json.loads((HERE / "queries.json").read_text())["queries"]
    tiers = build()
    ks = [1, 2, 3, 4, 5, 6]

    for q in queries:
        gt = set(q["ground_truth"])
        print(f"\n{q['id']}  (ground truth: {len(gt)} files in {len({f.split('/')[0] for f in gt})} dirs)")
        print(f"  {'k':>2}  {'flat tokens':>12} {'flat cov':>9}   tiered: "
              f"{run_tiered(q['query'], tiers)['tokens_loaded']} tokens, "
              f"coverage {len(gt & set(run_tiered(q['query'], tiers)['files_surfaced'])) / len(gt):.0%}")
        for k in ks:
            r = run_flat(q["query"], k)
            cov = len(gt & set(r["files_surfaced"])) / len(gt)
            bar = "#" * int(cov * 20)
            print(f"  {k:>2}  {r['tokens_loaded']:>12} {cov:>8.0%}   {bar}")

    print("\nInterpretation: find the smallest token spend at which each arm")
    print("reaches 100% ground-truth coverage per query. RESULTS.md records")
    print("those numbers; the real-Mimir arm is mimir_bridge_client.py.")


if __name__ == "__main__":
    main()
