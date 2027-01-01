#!/usr/bin/env python3
# DTG: 202701010110 | STATUS: CURRENT
"""Check one tutor reply (a text file) against its cited sources: lessons, manual sections, the README, pack
READMEs and guide-user.py output (#2mod1_guided_mode R2, D21). `--outputs` names a JSON list of the session's
guide-user.py results, each {"args": "<subcommand ...>", "text": "<output>"}; `--hints` a JSON list of the labelled
hint blocks the hooks gave, which the reply may copy whole. Prints TUTOR_REPLY_OK, or one
finding per line; exit 0 clean, 1 findings, 2 error."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402
from lib.curriculum import CurriculumError, load_curriculum  # noqa: E402
from lib.transcript_check import check_reply  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a tutor reply: cited facts, templated commands.")
    parser.add_argument("reply", help="file holding the reply text")
    parser.add_argument("--outputs", help="JSON file: the session's scripts/guide-user.py results [{args, text}]")
    parser.add_argument("--hints", help="JSON file: the labelled hint blocks the session's hooks gave [text]")
    args = parser.parse_args(argv)
    root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
    try:
        lessons = load_curriculum(root, cfg)
        text = Path(args.reply).read_text(encoding="utf-8")
        outputs = json.loads(Path(args.outputs).read_text(encoding="utf-8")) if args.outputs else None
        if outputs is not None and not isinstance(outputs, list):
            raise ValueError("--outputs must hold a JSON list")
        hints = json.loads(Path(args.hints).read_text(encoding="utf-8")) if args.hints else None
        if hints is not None and not isinstance(hints, list):
            raise ValueError("--hints must hold a JSON list")
    except (OSError, ValueError, CurriculumError) as exc:
        print(f"TUTOR_REPLY_ERROR: {exc}", file=sys.stderr)
        return 2
    findings = check_reply(text, lessons, root, outputs=outputs, hints=hints)
    for f in findings:
        print(f)
    if not findings:
        print("TUTOR_REPLY_OK")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
