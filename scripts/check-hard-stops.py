#!/usr/bin/env python3
# DTG: 202611180932 | STATUS: CURRENT
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402


def check_payload(payload: dict, cfg: dict) -> tuple[bool, str]:
    hs = cfg.get("hard_stops", {})
    tool_name = str(payload.get("tool_name", ""))
    tool_input = payload.get("tool_input", {}) or {}

    if tool_name in {"Bash", "run_command"}:
        cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
        for pat in hs.get("banned_bash_regex", []):
            if re.search(pat, cmd):
                return False, f"BANNED_BASH_PATTERN: matched {pat!r}"

    if tool_name in {"Edit", "Write", "edit_file", "write_file", "replace_file_content", "write_to_file"}:
        target_path = str(tool_input.get("file_path") or tool_input.get("Path") or tool_input.get("TargetFile") or "")
        for prot in hs.get("protected_paths", []):
            if prot and prot in target_path:
                return False, f"PROTECTED_PATH_DENIED: {target_path}"

    for rule in hs.get("banned_mcp_args", []):
        if ":" in rule:
            t_sub, bad_arg = rule.split(":", 1)
            if t_sub in tool_name and bad_arg in tool_input:
                return False, f"BANNED_MCP_ARG: {tool_name} forbids {bad_arg}"

    return True, "HARD_STOPS_OK"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PreToolUse hard-stop validator.")
    parser.add_argument("--payload-json", help="Optional JSON payload string (otherwise reads stdin if available).")
    args = parser.parse_args(argv)

    _, cfg, _ = load_config()
    raw = args.payload_json
    if raw is None and not sys.stdin.isatty():
        raw = sys.stdin.read().strip()

    if not raw:
        print("HARD_STOPS_OK (no payload)")
        return 0

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print("HARD_STOPS_OK (non-json payload)")
        return 0

    ok, msg = check_payload(payload, cfg)
    if not ok:
        print(json.dumps({"decision": "block", "reason": msg}))
        return 2
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
