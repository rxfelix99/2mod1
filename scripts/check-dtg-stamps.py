#!/usr/bin/env python3
# DTG: 202611271544 | STATUS: CURRENT
from __future__ import annotations

import argparse
import json
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402
from lib.dtg import now_dtg, validate_dtg_file  # noqa: E402

COMPACT_STAMP_RE = re.compile(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(?!\d)")
ISO_STAMP_RE = re.compile(
    r"(?<!\d)(20\d{2})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(?:[+-]\d{2}:?\d{2})?(?!\d|:|\.\d|Z)"
)
DATE_CMD_RE = re.compile(r"\bdate\b[^;\n|&]*\+%Y")
HEADER_DTG_MODIFIED_RE = re.compile(r"(?m)^\s*modified\s*:\s*['\"]?(?:20\d{10}|20\d{2}-\d{2}-\d{2}[T ]\d{2}:\d{2})")
HEADER_DTG_COMMENT_RE = re.compile(
    r"(?m)(?:<!--\s*DTG:\s*(?:20\d{10}|20\d{2}-\d{2}-\d{2}\S*)|^\s*#\s*DTG:\s*(?:20\d{10}|20\d{2}-\d{2}-\d{2}\S*))"
)
SCOPED_DOC_PATH_RE = re.compile(
    r"(?:^|/)(?:overlay/)?(?:memory|projects)/"
    r"|(?:^|/)(?:feedback|reference|project|user)_[^/\s\"']*\.md"
    r"|_(?:plan|sbs|log)\.md"
    r"|_README_[^/\s\"']*\.md",
    re.IGNORECASE,
)
FUTURE_SLACK = timedelta(minutes=2)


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


def added_text(tool_name: str, tool_input: dict) -> tuple[str, str]:
    """Return (added, unchanged) text tuple for file/shell tool inputs."""
    if not isinstance(tool_input, dict):
        return "", ""
    if tool_name in {"Write", "write_file", "write_to_file"}:
        return str(tool_input.get("content") or tool_input.get("Content") or ""), ""
    if tool_name in {"Edit", "edit_file", "replace_file_content"}:
        new_s = str(tool_input.get("new_string") or tool_input.get("Replacement") or tool_input.get("ReplacementContent") or "")
        old_s = str(tool_input.get("old_string") or tool_input.get("Target") or tool_input.get("TargetContent") or "")
        return new_s, old_s
    if tool_name == "MultiEdit":
        edits = tool_input.get("edits") or []
        new_parts = [str(e.get("new_string") or "") for e in edits if isinstance(e, dict)]
        old_parts = [str(e.get("old_string") or "") for e in edits if isinstance(e, dict)]
        return "\n".join(new_parts), "\n".join(old_parts)
    if tool_name in {"Bash", "run_command"}:
        return str(tool_input.get("command") or tool_input.get("CommandLine") or ""), ""
    return "", ""


def extract_stamps(text: str) -> list[tuple[str, datetime]]:
    """Extract valid YYYYMMDDhhmm and local ISO YYYY-MM-DDThh:mm timestamps."""
    out: list[tuple[str, datetime]] = []
    if not text:
        return out
    for rx in (COMPACT_STAMP_RE, ISO_STAMP_RE):
        for m in rx.finditer(text):
            try:
                y, mo, d, h, mi = (int(g) for g in m.groups())
                dt = datetime(y, mo, d, h, mi)
            except ValueError:
                continue
            out.append((m.group(0), dt))
    return out


def check_future_dtg_deny(tool_name: str, tool_input: dict, now: datetime | None = None) -> str | None:
    """Return block message if added text introduces a local timestamp > 2 minutes ahead of clock."""
    cur = (now or datetime.now()).replace(second=0, microsecond=0)
    added, unchanged = added_text(tool_name, tool_input)
    if not added:
        return None
    keep = {s for s, _ in extract_stamps(unchanged)}
    future = sorted({s for s, dt in extract_stamps(added) if s not in keep and dt > cur + FUTURE_SLACK})
    if future:
        return (
            f"FUTURE_DTG_DENIED: timestamp(s) {', '.join(future)} exceed live clock {cur:%Y%m%d%H%M}. "
            "Run `python3 scripts/check-dtg-stamps.py` or `date +%Y%m%d%H%M` instead of guessing."
        )
    return None


def check_header_dtg_warn(tool_name: str, tool_input: dict) -> str | None:
    """Return advisory warning when a header DTG/modified stamp is added to memory/project docs without `date`."""
    added, unchanged = added_text(tool_name, tool_input)
    if not added:
        return None
    if tool_name in {"Bash", "run_command"}:
        if not SCOPED_DOC_PATH_RE.search(added) or DATE_CMD_RE.search(added):
            return None
    elif tool_name in {"Write", "Edit", "MultiEdit", "write_file", "write_to_file", "edit_file", "replace_file_content"}:
        target = str(
            tool_input.get("file_path")
            or tool_input.get("path")
            or tool_input.get("Path")
            or tool_input.get("TargetFile")
            or ""
        )
        if not SCOPED_DOC_PATH_RE.search(target):
            return None
    else:
        return None

    existing = {
        m.group(0).strip()
        for rx in (HEADER_DTG_MODIFIED_RE, HEADER_DTG_COMMENT_RE)
        for m in rx.finditer(unchanged or "")
    }
    added_headers = [
        m.group(0).strip()
        for rx in (HEADER_DTG_MODIFIED_RE, HEADER_DTG_COMMENT_RE)
        for m in rx.finditer(added)
        if m.group(0).strip() not in existing
    ]
    if added_headers:
        return (
            f"DTG_HEADER_ADVISORY: net-new header stamp ({', '.join(added_headers)}) on memory/project doc — "
            "confirm it came from `date +%Y%m%d%H%M` or `scripts/check-dtg-stamps.py`, not memory."
        )
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Print current DTG, validate file DTG headers, or run hook checks.")
    parser.add_argument("--check", nargs="*", help="Files to validate DTG headers on.")
    parser.add_argument("--all", action="store_true", help="Validate DTG headers across all tracked scripts and docs.")
    parser.add_argument("--hook", action="store_true", help="Read PreToolUse JSON payload from stdin and enforce future-DTG guard.")
    parser.add_argument("--payload-json", help="Optional JSON payload for --hook testing.")
    args = parser.parse_args(argv)

    if args.hook:
        raw = args.payload_json
        if raw is None and not sys.stdin.isatty():
            raw = sys.stdin.read().strip()
        if not raw:
            return 0
        try:
            payload = json.loads(raw)
        except json.JSONDecodeError:
            return 0
        tool_name = str(payload.get("tool_name", ""))
        tool_input = payload.get("tool_input") or {}
        deny = check_future_dtg_deny(tool_name, tool_input)
        if deny:
            print(json.dumps({"decision": "block", "reason": deny}))
            return 2
        warn = check_header_dtg_warn(tool_name, tool_input)
        if warn:
            print(json.dumps({"hookSpecificOutput": {"additionalContext": warn}}))
        return 0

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
