#!/usr/bin/env python3
"""Build L0/L1/L2 tiers over toyrepo, mirroring OpenViking's context layers.

L0 abstract : first docstring line, ~1 line per file and per directory
L1 overview : per directory — file list with signatures and docstring lines
L2 details  : full file text, loaded on demand
"""

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parent / "toyrepo"


def _count_tokens(text: str) -> int:
    return len(text.split())


def _docstring_first_line(path: Path) -> str:
    tree = ast.parse(path.read_text())
    doc = ast.get_docstring(tree)
    return doc.split("\n")[0] if doc else path.stem


def _signatures(path: Path) -> list[str]:
    tree = ast.parse(path.read_text())
    sigs = []
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
            args = ", ".join(a.arg for a in node.args.args)
            sigs.append(f"{node.name}({args})")
    return sigs


def build() -> dict:
    """Return {l0: {uri: line}, l1: {dir_uri: text}, l2: {file_uri: text}}."""
    files = sorted(p for p in ROOT.rglob("*.py"))
    dirs = sorted({p.parent for p in files})

    l0, l1, l2 = {}, {}, {}
    for f in files:
        uri = str(f.relative_to(ROOT))
        l0[uri] = _docstring_first_line(f)
        l2[uri] = f.read_text()
    for d in dirs:
        dir_uri = str(d.relative_to(ROOT))
        entries = []
        for f in sorted(d.glob("*.py")):
            sigs = "; ".join(_signatures(f)[:3])
            entries.append(f"{f.name}: {l0[str(f.relative_to(ROOT))]} | defs: {sigs}")
        l1[dir_uri] = "\n".join(entries)
        l0[dir_uri + "/"] = f"directory with {len(entries)} modules"

    return {"l0": l0, "l1": l1, "l2": l2}


if __name__ == "__main__":
    tiers = build()
    l0_tokens = sum(_count_tokens(v) for v in tiers["l0"].values())
    l1_tokens = sum(_count_tokens(v) for v in tiers["l1"].values())
    l2_tokens = sum(_count_tokens(v) for v in tiers["l2"].values())
    print(f"L0 tree: {len(tiers['l0'])} entries, {l0_tokens} tokens")
    print(f"L1 overviews: {len(tiers['l1'])} dirs, {l1_tokens} tokens")
    print(f"L2 full text: {len(tiers['l2'])} files, {l2_tokens} tokens")
