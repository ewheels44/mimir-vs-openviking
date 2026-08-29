#!/usr/bin/env python3
"""Flat top-k chunk retrieval — the offline stand-in for Mimir's retrieval shape.

Mimir retrieves with LlamaIndex hybrid (vector + BM25) over ~1500-token AST-aware
chunks and returns full chunks at one granularity. This baseline reproduces that
*shape* — fixed-granularity chunks, similarity ranking, top-k full-text loads —
using TF-IDF cosine so the demo runs with zero API calls. The real Mimir arm is
mimir_bridge_client.py.
"""

import math
import re
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "toyrepo"
TOP_K = 3


def _tokens(text: str) -> list[str]:
    return re.findall(r"[a-z0-9_]+", text.lower())


def load_chunks() -> list[dict]:
    """One chunk per file (toy files are well under Mimir's 1500-token cap)."""
    chunks = []
    for f in sorted(ROOT.rglob("*.py")):
        text = f.read_text()
        chunks.append({"uri": str(f.relative_to(ROOT)), "text": text,
                       "tokens": len(text.split())})
    return chunks


def _tfidf_matrix(chunks: list[dict]):
    n = len(chunks)
    df = Counter()
    docs = []
    for c in chunks:
        tf = Counter(_tokens(c["text"]))
        docs.append(tf)
        df.update(tf.keys())
    weights = []
    for tf in docs:
        weights.append({t: (1 + math.log(n_t)) * math.log(n / df[t])
                        for t, n_t in tf.items()})
    return weights


def search(chunks, weights, query: str, k: int = TOP_K) -> list[dict]:
    q = Counter(_tokens(query))
    scored = []
    for c, w in zip(chunks, weights):
        score = sum(w[t] * q[t] for t in q if t in w)
        norm = math.sqrt(sum(v * v for v in w.values())) or 1.0
        scored.append({**c, "score": score / norm})
    return sorted(scored, key=lambda x: -x["score"])[:k]


if __name__ == "__main__":
    chunks = load_chunks()
    weights = _tfidf_matrix(chunks)
    for hit in search(chunks, weights, "Where is rate limiting enforced and what storage does it use?"):
        print(f"{hit['score']:.3f}  {hit['uri']}  ({hit['tokens']} tokens)")
