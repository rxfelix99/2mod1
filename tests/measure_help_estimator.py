#!/usr/bin/env python3
# DTG: 202612211849 | STATUS: CURRENT
"""Measure the help-level estimator once on a held-out set (#2mod1_guided_mode spec §10, D20).

Usage: python3 tests/measure_help_estimator.py <file.json> [...]  (each a JSON array, or text holding one, of
{"id", "label", "turns"}). Prints agreement per level and overall with the 95% Wilson lower bound, and the
number of `more` sessions estimated `less`. Exit 0 when the floor holds (lower bound >= 0.60 and no `more`
estimated `less`), 1 when it does not, 2 on bad input. Not a unit test: the held-out set is read once.
"""
from __future__ import annotations

import json
import math
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))
from lib import estimator  # noqa: E402
from lib.config import load_config  # noqa: E402

FLOOR = 0.60


def wilson_lower(k: int, n: int, z: float = 1.959964) -> float:
    if n == 0:
        return 0.0
    p = k / n
    centre = p + z * z / (2 * n)
    margin = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n))
    return (centre - margin) / (1 + z * z / n)


def load(paths: list[str]) -> list[dict]:
    sessions: list[dict] = []
    for p in paths:
        text = Path(p).read_text(encoding="utf-8")
        m = re.search(r"\[.*\]", text, re.S)
        if not m:
            raise ValueError(f"{p}: no JSON array")
        sessions += json.loads(m.group(0))
    return sessions


def main(argv: list[str]) -> int:
    if not argv:
        print(__doc__.strip().splitlines()[2], file=sys.stderr)
        return 2
    try:
        sessions = load(argv)
    except (OSError, ValueError) as exc:
        print(f"cannot read: {exc}", file=sys.stderr)
        return 2
    import os
    import tempfile
    with tempfile.TemporaryDirectory() as empty:  # the core config only, never a clone's own overlay
        os.environ["TWOMOD1_OVERLAY"] = empty
        root, cfg, _ = load_config(ROOT)
        vocab = estimator.Vocab.from_repo(root, cfg)
    rows = [(s["id"], s["label"], estimator.estimate(s["turns"], vocab)) for s in sessions]
    print("label  n   agree  rate   wilson95_low   estimated more/some/less")
    for level in estimator.BANDS:
        mine = [r for r in rows if r[1] == level]
        k = sum(r[1] == r[2] for r in mine)
        dist = "/".join(str(sum(r[2] == b for r in mine)) for b in estimator.BANDS)
        print(f"{level:5}  {len(mine):2}  {k:5}  {k / max(len(mine), 1):.3f}  {wilson_lower(k, len(mine)):.4f}         {dist}")
    k, n = sum(r[1] == r[2] for r in rows), len(rows)
    low = wilson_lower(k, n)
    worst = [r[0] for r in rows if r[1] == "more" and r[2] == "less"]
    print(f"all    {n:2}  {k:5}  {k / max(n, 1):.3f}  {low:.4f}")
    print(f"more estimated less: {len(worst)} {worst}")
    print("misplaced: " + ", ".join(f"{i} {a}->{b}" for i, a, b in rows if a != b))
    ok = low >= FLOOR and not worst
    print(f"FLOOR {'PASS' if ok else 'MISS'}: wilson95_low {low:.4f} vs {FLOOR}, more->less {len(worst)}")
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
