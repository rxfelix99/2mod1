#!/usr/bin/env python3
# DTG: 202612171551 | STATUS: CURRENT
"""Guided-mode hint entry, registered beside run-hook.py (#2mod1_guided_mode spec §1, §3 to §6).

At the standard level, or in a headless run (TWOMOD1_HEADLESS=1), it prints nothing and writes nothing.
At guided it prints one document per stream: Claude Code `{"systemMessage": ...}` (the user sees it, the
model does not); Antigravity `{"injectSteps": [...]}` under the fixed label, or `{}`. It never sets a
decision and always exits 0, so a fault here cannot block a turn.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402

EVENTS = ["session_start", "user_prompt_submit", "user_prompt_expansion", "post_tool_use", "pre_invocation"]


def _hints(guide, event: str, harness: str, payload: dict) -> list[str]:
    if harness == "claude":
        if event == "user_prompt_submit":
            guide.session.new_turn()
            return guide.topics(str(payload.get("prompt") or ""))
        if event == "user_prompt_expansion":
            return guide.after(str(payload.get("command_name") or ""), ("command", "skill"))
        if event == "post_tool_use" and payload.get("tool_name") == "Skill":
            tool_input = payload.get("tool_input") or {}
            return guide.after(str(tool_input.get("skill") or ""), ("skill",)) if isinstance(tool_input, dict) else []
        return []
    if event == "pre_invocation":
        try:
            first = int(payload.get("invocationNum", 0)) == 0
        except (TypeError, ValueError):
            first = False
        if not first:
            return []
        guide.session.new_turn()
        return guide.take_pending_skills() + guide.topics(str(payload.get("lastUserInput") or ""))
    return []


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="2mod1 guided-mode hints (prints nothing at the standard level).")
    parser.add_argument("event", choices=EVENTS)
    parser.add_argument("--harness", choices=["claude", "agy"], required=True)
    args = parser.parse_args(argv)

    root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
    from lib import guidance  # after the config: the standard level returns before this import's work

    if not guidance.active(cfg, warn_stream=sys.stderr):
        return 0
    quiet = "{}\n" if args.harness == "agy" else ""
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            raise ValueError("payload is not an object")
        guide = guidance.Guide(root, cfg, args.harness, guidance.session_id(payload, args.harness))
        hints = _hints(guide, args.event, args.harness, payload)
        guide.session.save()
    except Exception:  # a hint is never worth a failed hook
        sys.stdout.write(quiet)
        return 0
    if not hints:
        sys.stdout.write(quiet)
    elif args.harness == "claude":
        print(json.dumps({"systemMessage": "\n\n".join(hints)}))
    else:
        print(json.dumps({"injectSteps": [{"systemMessage": {"systemMessage": guidance.agy_text(hints)}}]}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
