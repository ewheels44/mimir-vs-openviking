#!/usr/bin/env python3
"""Real-Mimir arm: query Mimir through its public JSON bridge (subprocess).

Mimir is treated strictly as a black box — stdin JSON in, stdout JSON out —
exactly the interface its host editor (ecode) uses. No Mimir internals are
imported. Requires a Mimir checkout, an indexed target project, and an
embedding API key (Mimir calls OpenAI/OpenRouter for embeddings).

Setup:
    cd /path/to/Mimir && bash install.sh
    cd /path/to/target/project
    echo '{"action":"init"}' | python3 /path/to/Mimir/mimir_bridge.py
    # then index: python /path/to/Mimir/src/mimir/mimir-index.py --reindex

Usage:
    export OPENROUTER_API_KEY=sk-...
    python3 mimir_bridge_client.py --mimir /path/to/Mimir \
        --project /path/to/indexed/project
"""

import argparse
import json
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent


def mimir_search(mimir_root: Path, project_root: Path, query: str,
                 top_k: int = 3) -> dict:
    """One `search` action through the bridge; returns parsed JSON."""
    payload = json.dumps({"action": "search",
                          "params": {"query": query, "top_k": top_k}})
    result = subprocess.run(
        [sys.executable, str(mimir_root / "mimir_bridge.py")],
        input=payload, capture_output=True, text=True,
        env={"PROJECT_ROOT": str(project_root), "PATH": __import__("os").environ["PATH"],
             "OPENROUTER_API_KEY": __import__("os").environ.get("OPENROUTER_API_KEY", "")},
        timeout=120,
    )
    if result.returncode != 0:
        raise RuntimeError(f"bridge failed: {result.stderr[-500:]}")
    return json.loads(result.stdout)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--mimir", required=True, help="path to Mimir checkout")
    ap.add_argument("--project", required=True, help="indexed project root")
    ap.add_argument("--top-k", type=int, default=3)
    args = ap.parse_args()

    queries = json.loads((HERE / "queries.json").read_text())["queries"]
    rows = []
    for q in queries:
        resp = mimir_search(Path(args.mimir), Path(args.project), q["query"], args.top_k)
        files = [r.get("source", "?") for r in resp.get("results", [])]
        gt = set(q["ground_truth"])
        cov = len(gt & set(files)) / len(gt)
        rows.append({"id": q["id"], "files": files, "coverage": cov,
                     "raw": resp})
        print(f"{q['id']:<28} coverage {cov:.0%}  files: {files}")

    print("\nTODO: record tokens per query from the project's "
          ".knowledge/cost_metrics.jsonl and write RESULTS.md. "
          "Do not estimate — copy the logged values.")


if __name__ == "__main__":
    main()
