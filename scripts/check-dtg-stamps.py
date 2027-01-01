#!/usr/bin/env python3
# DTG: 202701010143 | STATUS: CURRENT
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import tempfile
from datetime import datetime, timedelta, timezone
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402
from lib.dtg import now_dtg, validate_dtg_file  # noqa: E402

COMPACT_STAMP_RE = re.compile(r"(?<!\d)(20\d{2})(\d{2})(\d{2})(\d{2})(\d{2})(?!\d)")
# A trailing UTC offset (`+05:30`, `-0800`, `+02`) is read and the stamp converted to local time before any
# comparison with the local clock; ignoring it made a correct UTC-offset stamp look hours in the future.
ISO_STAMP_RE = re.compile(
    r"(?<!\d)(20\d{2})-(\d{2})-(\d{2})[T ](\d{2}):(\d{2})(?::\d{2}(?:\.\d+)?)?(?!\d|:|\.\d|Z)"
    r"(?:(?P<sign>[+-])(?P<oh>\d{2})(?::?(?P<om>[0-5]\d))?(?!\d|:\d))?"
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

# Header-stamp traceability: a net-new header DTG must equal a `date` reading the agent actually saw.
DATE_READING_CMD_RE = re.compile(r"\bdate\b[^;\n|&]*\+%Y%m%d%H%M")
HEADER_STAMP_VALUE_RE = re.compile(
    r"(?m)(?:<!--\s*DTG:\s*|^\s*#\s*DTG:\s*|^\s*(?:dtg|modified)\s*:\s*['\"]?)(20\d{10})(?!\d)"
)
STAMPED_EXT = (".py", ".sh", ".md")
TARGET_FILE_RE = re.compile(r"""([^\s'"`;|&()<>]+\.(?:py|sh|md))(?=$|[\s'"`;|&()<>])""")
BASH_WRITE_RE = re.compile(r"(?:>>?|\btee\b|\bsed\s+(?:-[A-Za-z]*\s+)*-i|<<)")
WRITE_HEADER_LINES = 15
READING_TOKEN_RE = re.compile(r"(?<!\d)(20\d{10})(?!\d)")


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


def agy_edit_pairs(tool_input: dict) -> list[tuple[str, str]]:
    """Every (added, replaced) text pair of an Antigravity edit call.

    `edit_file` sends Target and Replacement, or an `Edits` list of such pairs (which can arrive as JSON text);
    `multi_replace_file_content` sends `ReplacementChunks`. Text that cannot be parsed counts as added text,
    so the stamp checks still see it.
    """
    edits: list = [tool_input]
    for key in ("Edits", "ReplacementChunks"):
        chunks = tool_input.get(key) or []
        if isinstance(chunks, str):
            try:
                chunks = json.loads(chunks)
            except ValueError:
                pass
        edits += chunks if isinstance(chunks, list) else [chunks]
    pairs = []
    for c in edits:
        if isinstance(c, dict):
            pairs.append((str(c.get("Replacement") or c.get("ReplacementContent") or ""),
                          str(c.get("Target") or c.get("TargetContent") or "")))
        elif isinstance(c, str):
            pairs.append((c, ""))
    return pairs


def added_text(tool_name: str, tool_input: dict) -> tuple[str, str]:
    """Return (added, unchanged) text tuple for file/shell tool inputs."""
    if not isinstance(tool_input, dict):
        return "", ""
    if tool_name in {"Write", "write_file", "write_to_file"}:
        return str(tool_input.get("content") or tool_input.get("Content") or ""), ""
    if tool_name in {"Edit", "edit_file", "replace_file_content", "multi_replace_file_content"}:
        pairs = [(str(tool_input.get("new_string") or ""), str(tool_input.get("old_string") or ""))]
        pairs += agy_edit_pairs(tool_input)
        return "\n".join(n for n, _ in pairs if n), "\n".join(o for _, o in pairs if o)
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
                y, mo, d, h, mi = (int(g) for g in m.groups()[:5])
                dt = datetime(y, mo, d, h, mi)
            except ValueError:
                continue
            out.append(_to_local(m, dt))
    return out


def _to_local(m: re.Match, dt: datetime) -> tuple[str, datetime]:
    """Return (token, local naive time). An ISO stamp with a UTC offset is converted to the local zone.

    `10:00-11:00` after a space with no seconds is a time range, not an offset, and an offset outside
    -12:00..+14:00 is not a real zone: both keep the stamp as written, without the suffix.
    """
    tok = m.group(0)
    sign = m.groupdict().get("sign")
    if not sign:
        return tok, dt
    off = timedelta(hours=int(m.group("oh")), minutes=int(m.group("om") or 0))
    if sign == "-":
        off = -off
    time_range = sign == "-" and tok[10] == " " and tok[16] != ":"
    if time_range or not timedelta(hours=-12) <= off <= timedelta(hours=14):
        return tok[: m.start("sign") - m.start()], dt
    return tok, dt.replace(tzinfo=timezone(off)).astimezone().replace(tzinfo=None)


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


BASH_HEADER_STAMP_RE = re.compile(r"(?:<!--\s*DTG:|#\s*DTG:|\b(?:dtg|modified)\s*:\s*['\"]?)\s*(20\d{10})(?!\d)")
READING_LINE_RE = re.compile(r"(?m)^\s*(?:DTG=)?(20\d{10})\s*$")
DTG_SCRIPT_READING_RE = re.compile(r"check-dtg-stamps\.py\s*(?:$|[;&|\n)])")
BASH_TOOLS = {"Bash", "run_command"}
WRITE_FILE_TOOLS = {"Write", "write_file", "write_to_file"}
EDIT_FILE_TOOLS = {"Edit", "MultiEdit", "edit_file", "replace_file_content", "multi_replace_file_content"}


def runs_date_reading(cmd: str) -> bool:
    """True if a shell command prints the clock as YYYYMMDDhhmm (`date +%Y%m%d%H%M` or bare check-dtg-stamps.py)."""
    return bool(DATE_READING_CMD_RE.search(cmd) or DTG_SCRIPT_READING_RE.search(cmd))


def _state_file(session_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id)[:80]
    base = os.environ.get("TWOMOD1_DTG_STATE_DIR") or str(Path(tempfile.gettempdir()) / "2mod1_dtg_state")
    return Path(base) / safe


def record_date_reading(tool_name: str, tool_input: dict, session_id: str = "", now: datetime | None = None) -> None:
    """Remember this minute (and the next, for a minute rollover) when a shell command reads the clock.

    The hook runs just before the command, so the command prints one of these two values.
    """
    if not session_id or tool_name not in BASH_TOOLS or not isinstance(tool_input, dict):
        return
    cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
    if not runs_date_reading(cmd):
        return
    cur = now or datetime.now()
    vals = {cur.strftime("%Y%m%d%H%M"), (cur + timedelta(minutes=1)).strftime("%Y%m%d%H%M")}
    try:
        p = _state_file(session_id)
        p.parent.mkdir(parents=True, exist_ok=True)
        with p.open("a", encoding="utf-8") as f:
            f.write("\n".join(sorted(vals)) + "\n")
    except OSError:
        pass


def state_readings(session_id: str) -> set[str] | None:
    """Readings the hook recorded for this session; None without a session id (no safe scope) or state."""
    if not session_id:
        return None
    try:
        return set(READING_TOKEN_RE.findall(_state_file(session_id).read_text(encoding="utf-8")))
    except OSError:
        return None


def transcript_readings(transcript_path: str) -> set[str] | None:
    """Clock values printed by clock-reading shell commands in a Claude Code transcript; None if unreadable."""
    if not transcript_path:
        return None
    try:
        lines = Path(transcript_path).read_text(encoding="utf-8", errors="replace").splitlines()
    except OSError:
        return None
    reading_ids: set[str] = set()
    results: dict[str, list[str]] = {}
    for line in lines:
        try:
            rec = json.loads(line)
        except (json.JSONDecodeError, ValueError):
            continue
        content = (rec.get("message") or {}).get("content") if isinstance(rec, dict) else None
        if not isinstance(content, list):
            continue
        for item in content:
            if not isinstance(item, dict):
                continue
            if item.get("type") == "tool_use":
                cmd = str((item.get("input") or {}).get("command") or "")
                if runs_date_reading(cmd):
                    reading_ids.add(str(item.get("id")))
            elif item.get("type") == "tool_result":
                body = item.get("content")
                if isinstance(body, list):
                    body = "\n".join(str(b.get("text", "")) for b in body if isinstance(b, dict))
                results.setdefault(str(item.get("tool_use_id")), []).append(str(body or ""))
    out: set[str] = set()
    for rid in reading_ids:
        for body in results.get(rid, []):
            out.update(READING_LINE_RE.findall(body))
    return out


def _disk_header_stamps(paths: list[str], cwd: str | None) -> set[str]:
    out: set[str] = set()
    for raw in paths:
        p = Path(raw)
        if not p.is_absolute() and cwd:
            p = Path(cwd) / p
        try:
            with p.open(encoding="utf-8", errors="replace") as f:
                head = "".join(f.readline() for _ in range(WRITE_HEADER_LINES))
        except OSError:
            continue
        out.update(HEADER_STAMP_VALUE_RE.findall(head))
    return out


def check_header_dtg_trace(
    tool_name: str,
    tool_input: dict,
    session_id: str = "",
    transcript_path: str = "",
    cwd: str | None = None,
) -> str | None:
    """Deny a net-new header DTG on a .py/.sh/.md file unless it equals a clock reading seen this session.

    Readings come from the session transcript (Claude Code) and from the hook's own state file. With
    neither source available the check stays silent and the header advisory applies instead.
    A command that reads the clock itself is allowed. Stamps already in the old text or in the target
    file's header on disk are kept, so a `sed` or Edit that swaps an old stamp is judged on the new one only.
    """
    if not isinstance(tool_input, dict):
        return None
    if tool_name in BASH_TOOLS:
        cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
        targets = TARGET_FILE_RE.findall(cmd)
        if not targets or not BASH_WRITE_RE.search(cmd) or runs_date_reading(cmd):
            return None
        new = set(BASH_HEADER_STAMP_RE.findall(cmd))
        unchanged = ""
    elif tool_name in WRITE_FILE_TOOLS | EDIT_FILE_TOOLS:
        target = _extract_path(tool_input)
        if not target.endswith(STAMPED_EXT):
            return None
        targets = [target]
        added, unchanged = added_text(tool_name, tool_input)
        if tool_name in WRITE_FILE_TOOLS:
            added = "".join(added.splitlines(keepends=True)[:WRITE_HEADER_LINES])
        new = set(HEADER_STAMP_VALUE_RE.findall(added))
    else:
        return None
    new -= set(HEADER_STAMP_VALUE_RE.findall(unchanged)) | _disk_header_stamps(targets, cwd)
    if not new:
        return None
    readings: set[str] = set()
    sources = 0
    for got in (transcript_readings(transcript_path), state_readings(session_id)):
        if got is not None:
            sources += 1
            readings |= got
    if sources == 0:
        return None
    untraced = sorted(s for s in new if s not in readings)
    if untraced:
        return (
            f"UNTRACED_HEADER_DTG_DENIED: header stamp(s) {', '.join(untraced)} match no clock reading this session. "
            "Run `date +%Y%m%d%H%M` and copy its output, or compute the stamp in the same command."
        )
    return None


def _extract_path(tool_input: dict) -> str:
    return str(
        tool_input.get("file_path")
        or tool_input.get("path")
        or tool_input.get("Path")
        or tool_input.get("TargetFile")
        or ""
    )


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
        session_id = str(payload.get("session_id") or "")
        record_date_reading(tool_name, tool_input, session_id)
        deny = check_future_dtg_deny(tool_name, tool_input) or check_header_dtg_trace(
            tool_name, tool_input, session_id, str(payload.get("transcript_path") or ""), payload.get("cwd")
        )
        if deny:
            print(json.dumps({"decision": "block", "reason": deny}))
            return 2
        warn = check_header_dtg_warn(tool_name, tool_input)
        if warn:
            print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": warn}}))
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
