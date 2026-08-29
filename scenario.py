#!/usr/bin/env python3
"""Run the orientation scenario through both simulated arms.

Arm 1 (flat)     : TF-IDF top-k whole-file chunks — Mimir's retrieval *shape*.
Arm 2 (tiered)   : L0 tree walk -> L1 directory overviews -> L2 on demand,
                   mirroring OpenViking's directory-recursive escalation.

Reports tokens loaded and ground-truth coverage per query. Deterministic, offline.
"""

import json
from pathlib import Path

from flat_baseline import TOP_K, _tfidf_matrix, load_chunks, search
from tiered_index import build

HERE = Path(__file__).resolve().parent


def run_flat(query: str) -> dict:
    chunks = load_chunks()
    weights = _tfidf_matrix(chunks)
    hits = search(chunks, weights, query, TOP_K)
    return {"strategy": f"flat top-{TOP_K} whole-file chunks",
            "files_surfaced": [h["uri"] for h in hits],
            "tokens_loaded": sum(h["tokens"] for h in hits)}


def run_tiered(query: str, tiers: dict) -> dict:
    import re

    def score(text: str) -> float:
        q = set(re.findall(r"[a-z0-9_]+", query.lower()))
        t = set(re.findall(r"[a-z0-9_]+", text.lower()))
        return len(q & t) / (len(q) or 1)

    loaded = {"l0": True, "l1": [], "l2": []}
    tokens = sum(len(v.split()) for v in tiers["l0"].values())

    dir_scores = sorted(((score(tiers["l1"][d]), d) for d in tiers["l1"]), reverse=True)
    for s, d in dir_scores[:2]:
        if s == 0:
            break
        loaded["l1"].append(d)
        tokens += len(tiers["l1"][d].split())

    file_scores = []
    for d in loaded["l1"]:
        for fname in tiers["l1"][d].splitlines():
            uri = f"{d}/{fname.split(':')[0]}"
            file_scores.append((score(fname), uri))
    for s, uri in sorted(file_scores, reverse=True)[:4]:
        if s == 0:
            break
        loaded["l2"].append(uri)
        tokens += len(tiers["l2"][uri].split())

    return {"strategy": "tiered L0->L1->L2",
            "files_surfaced": loaded["l2"],
            "tokens_loaded": tokens,
            "escalation": loaded}


def main() -> None:
    queries = json.loads((HERE / "queries.json").read_text())["queries"]
    tiers = build()

    print(f"{'query':<28} {'flat: tokens':>12} {'flat: cov':>10} "
          f"{'tiered: tokens':>15} {'tiered: cov':>12}")
    print("-" * 82)
    rows = []
    for q in queries:
        flat = run_flat(q["query"])
        tiered = run_tiered(q["query"], tiers)
        gt = set(q["ground_truth"])
        flat_cov = len(gt & set(flat["files_surfaced"])) / len(gt)
        tier_cov = len(gt & set(tiered["files_surfaced"])) / len(gt)
        print(f"{q['id']:<28} {flat['tokens_loaded']:>12} {flat_cov:>9.0%} "
              f"{tiered['tokens_loaded']:>15} {tier_cov:>11.0%}")
        rows.append({"id": q["id"], "flat": {**flat, "coverage": flat_cov},
                     "tiered": {**tiered, "coverage": tier_cov}})

    flat_total = sum(r["flat"]["tokens_loaded"] for r in rows)
    tier_total = sum(r["tiered"]["tokens_loaded"] for r in rows)
    flat_cov = sum(r["flat"]["coverage"] for r in rows) / len(rows)
    tier_cov = sum(r["tiered"]["coverage"] for r in rows) / len(rows)
    print("-" * 82)
    print(f"{'TOTAL':<28} {flat_total:>12} {flat_cov:>9.0%} {tier_total:>15} {tier_cov:>11.0%}")
    print("\nThese are simulated-arm numbers. Real-Mimir numbers come from")
    print("mimir_bridge_client.py + RESULTS.md once a key is provided.")


if __name__ == "__main__":
    main()
