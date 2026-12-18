#!/usr/bin/env python3
# DTG: 202612180911 | STATUS: CURRENT
"""Check one tutor reply (a text file) against the lessons: cited facts and templated commands only
(#2mod1_guided_mode R2). Prints TUTOR_REPLY_OK, or one finding per line; exit 0 clean, 1 findings, 2 error."""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402
from lib.curriculum import CurriculumError, load_curriculum  # noqa: E402
from lib.transcript_check import check_reply  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Check a tutor reply: cited facts, templated commands.")
    parser.add_argument("reply", help="file holding the reply text")
    args = parser.parse_args(argv)
    root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
    try:
        lessons = load_curriculum(root, cfg)
        text = Path(args.reply).read_text(encoding="utf-8")
    except (OSError, CurriculumError) as exc:
        print(f"TUTOR_REPLY_ERROR: {exc}", file=sys.stderr)
        return 2
    findings = check_reply(text, lessons, root)
    for f in findings:
        print(f)
    if not findings:
        print("TUTOR_REPLY_OK")
    return 1 if findings else 0


if __name__ == "__main__":
    raise SystemExit(main())
