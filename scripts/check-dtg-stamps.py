#!/usr/bin/env python3
# DTG: 202611180948 | STATUS: CURRENT
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402
from lib.dtg import now_dtg, validate_dtg_file  # noqa: E402


def iter_all_stamped_files(root: Path) -> list[Path]:
    skip_dirs = {".git", ".2mod1", "__pycache__", ".pytest_cache", "tmp", "overlay", ".claude", ".agents/skills", "tests/fixtures"}
    files: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file() or p.suffix not in {".py", ".sh", ".md"}:
            continue
        rel = str(p.relative_to(root))
        if any(rel == s or rel.startswith(s + "/") for s in skip_dirs):
            continue
        files.append(p)
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print current DTG or validate file DTG headers.")
    parser.add_argument("--check", nargs="*", help="Files to validate DTG headers on.")
    parser.add_argument("--all", action="store_true", help="Validate DTG headers across all tracked scripts and docs.")
    args = parser.parse_args(argv)

    root, _, _ = load_config()
    targets: list[Path] = []
    if args.all:
        targets = iter_all_stamped_files(root)
    elif args.check:
        for raw in args.check:
            p = Path(raw)
            targets.append(p if p.is_absolute() else (root / p))

    if targets:
        failures = []
        for p in targets:
            if not p.is_file():
                failures.append(f"MISSING: {p}")
                continue
            ok, dtg = validate_dtg_file(p)
            if not ok:
                failures.append(f"INVALID_DTG: {p.relative_to(root)} ({dtg})")
        if failures:
            for f in failures:
                print(f, file=sys.stderr)
            return 1
        print(f"DTG_OK: {len(targets)} file(s) valid")
        return 0

    print(f"DTG={now_dtg()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
