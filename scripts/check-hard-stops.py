#!/usr/bin/env python3
# DTG: 202611271544 | STATUS: CURRENT
from __future__ import annotations

import argparse
import importlib.util
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402

_DTG_SPEC = importlib.util.spec_from_file_location("check_dtg_stamps", Path(__file__).resolve().parent / "check-dtg-stamps.py")
_DTG_MOD = importlib.util.module_from_spec(_DTG_SPEC) if _DTG_SPEC and _DTG_SPEC.loader else None
if _DTG_SPEC and _DTG_SPEC.loader and _DTG_MOD is not None:
    _DTG_SPEC.loader.exec_module(_DTG_MOD)

BASH_TOOLS = {"Bash", "run_command"}
WRITE_TOOLS = {"Edit", "Write", "MultiEdit", "edit_file", "write_file", "replace_file_content", "write_to_file"}
READ_TOOLS = {"Read", "Grep", "Glob", "read_file", "view_file", "grep_search", "find_by_name", "list_dir"}
BASH_READ_CMD_RE = re.compile(
    r"(?:^|[;|&(]\s*)(?:sudo\s+|env\s+)?(?:cat|head|tail|less|more|grep|egrep|fgrep|rg|ag|ls|find|fd|cp|mv|sed|awk|strings|sqlite3|wc|diff|cmp|xxd|od)\b"
)


def _extract_target_path(tool_input: dict) -> str:
    return str(
        tool_input.get("file_path")
        or tool_input.get("path")
        or tool_input.get("Path")
        or tool_input.get("TargetFile")
        or tool_input.get("SearchPath")
        or tool_input.get("SearchDirectory")
        or tool_input.get("DirectoryPath")
        or ""
    )


def _path_matches(target_path: str, patterns: list[str]) -> bool:
    if not target_path:
        return False
    t_slash = target_path.rstrip("/") + "/"
    for prot in patterns:
        if not prot:
            continue
        if prot in target_path or (prot.endswith("/") and prot in t_slash):
            return True
    return False


def check_payload(payload: dict, cfg: dict) -> tuple[bool, str, str | None]:
    hs = cfg.get("hard_stops", {})
    tool_name = str(payload.get("tool_name", ""))
    tool_input = payload.get("tool_input", {}) or {}

    if tool_name in BASH_TOOLS:
        cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
        for pat in hs.get("banned_bash_regex", []):
            if re.search(pat, cmd):
                return False, f"BANNED_BASH_PATTERN: matched {pat!r}", None
        if BASH_READ_CMD_RE.search(cmd):
            for prot in hs.get("protected_read_paths", []):
                if prot and (prot in cmd or (prot.endswith("/") and re.search(rf"(?:^|[\s/'\"=]){re.escape(prot.rstrip('/'))}(?:\b|/|$)", cmd))):
                    return False, f"PROTECTED_READ_PATH_DENIED: {prot!r} matched in Bash command", None

    if tool_name in WRITE_TOOLS:
        target_path = _extract_target_path(tool_input)
        if _path_matches(target_path, hs.get("protected_paths", [])):
            return False, f"PROTECTED_PATH_DENIED: {target_path}", None

    if tool_name in READ_TOOLS:
        target_path = _extract_target_path(tool_input)
        if _path_matches(target_path, hs.get("protected_read_paths", [])):
            return False, f"PROTECTED_READ_PATH_DENIED: {target_path}", None

    for rule in hs.get("banned_mcp_args", []):
        if ":" in rule:
            t_sub, bad_arg = rule.split(":", 1)
            if t_sub in tool_name and bad_arg in tool_input:
                return False, f"BANNED_MCP_ARG: {tool_name} forbids {bad_arg}", None

    if _DTG_MOD is not None:
        future_err = _DTG_MOD.check_future_dtg_deny(tool_name, tool_input)
        if future_err:
            return False, future_err, None
        advisory = _DTG_MOD.check_header_dtg_warn(tool_name, tool_input)
        if advisory:
            return True, "HARD_STOPS_OK", advisory

    return True, "HARD_STOPS_OK", None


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

    ok, msg, advisory = check_payload(payload, cfg)
    if not ok:
        print(json.dumps({"decision": "block", "reason": msg}))
        return 2
    if advisory:
        print(json.dumps({"hookSpecificOutput": {"additionalContext": advisory}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
