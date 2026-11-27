#!/usr/bin/env python3
# DTG: 202611271544 | STATUS: CURRENT
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402
from lib.dtg import now_dtg  # noqa: E402


def evaluate_quota(
    mode: str,
    five_hour: float,
    weekly_pace: float,
    reset_minutes: int,
    peer_five_hour: float = 100.0,
    peer_weekly_pace: float = 1.0,
) -> str:
    if mode == "1mod":
        if five_hour > 40 and weekly_pace >= 1.0:
            return "OK"
        if five_hour > 30:
            return "WARN"
        return "PARK"

    if five_hour > 40 and weekly_pace >= 1.0:
        return "OK"
    elif five_hour > 30:
        return "WARN"
    elif reset_minutes <= 60 and weekly_pace >= 1.0:
        return "PARK"
    elif peer_weekly_pace >= 1.0 and peer_five_hour > 30:
        return "RELIEVE NOW"
    else:
        return "PARK"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Evaluate 1mod/2mod Pro-tier quota tripwires.")
    parser.add_argument("--status", action="store_true", help="Print last recorded quota state.")
    parser.add_argument("--record", action="store_true", help="Record and evaluate a quota reading.")
    parser.add_argument("--harness", choices=["claude", "agy"], default="claude")
    parser.add_argument("--five-hour", type=float, default=100.0)
    parser.add_argument("--weekly", type=float, default=1.0, help="Weekly pace ratio (>= 1.0 means healthy).")
    parser.add_argument("--reset-minutes", type=int, default=180)
    parser.add_argument("--peer-five-hour", type=float, default=100.0)
    parser.add_argument("--peer-weekly", type=float, default=1.0)
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    mode = cfg.get("workspace", {}).get("mode", "1mod")
    state_file = root / ".2mod1" / "quota_state.json"

    if args.record:
        verdict = evaluate_quota(
            mode=mode,
            five_hour=args.five_hour,
            weekly_pace=args.weekly,
            reset_minutes=args.reset_minutes,
            peer_five_hour=args.peer_five_hour,
            peer_weekly_pace=args.peer_weekly,
        )
        dtg = now_dtg()
        state = {
            "dtg": dtg,
            "mode": mode,
            "harness": args.harness,
            "five_hour": args.five_hour,
            "weekly_pace": args.weekly,
            "reset_minutes": args.reset_minutes,
            "verdict": verdict,
        }
        state_file.parent.mkdir(parents=True, exist_ok=True)
        state_file.write_text(json.dumps(state, indent=2) + "\n", encoding="utf-8")
        print(f"QUOTA_{verdict.replace(' ', '_')}: mode={mode} harness={args.harness} 5h={args.five_hour}% dtg={dtg}")
        return 0

    if state_file.is_file():
        data = json.loads(state_file.read_text(encoding="utf-8"))
        print(
            f"QUOTA_{data['verdict'].replace(' ', '_')}: mode={mode} "
            f"harness={data['harness']} 5h={data['five_hour']}% dtg={data['dtg']}"
        )
    else:
        print(f"QUOTA_UNMEASURED: mode={mode} (run /usage in harness and record via --record)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
