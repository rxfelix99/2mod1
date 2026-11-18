#!/usr/bin/env python3
# DTG: 202611180933 | STATUS: CURRENT
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402
from lib.dtg import now_dtg, validate_dtg_file  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print current DTG or validate file DTG headers.")
    parser.add_argument("--check", nargs="*", help="Files to validate DTG headers on.")
    args = parser.parse_args(argv)

    root, _, _ = load_config()
    if args.check:
        failures = []
        for raw in args.check:
            p = Path(raw)
            if not p.is_absolute():
                p = root / p
            if not p.is_file():
                failures.append(f"MISSING: {raw}")
                continue
            ok, dtg = validate_dtg_file(p)
            if not ok:
                failures.append(f"INVALID_DTG: {raw} ({dtg})")
        if failures:
            for f in failures:
                print(f, file=sys.stderr)
            return 1
        print(f"DTG_OK: {len(args.check)} file(s) valid")
        return 0

    print(f"DTG={now_dtg()}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
