#!/usr/bin/env python3
# DTG: 202612160359 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path
from typing import Optional, Tuple

_BUILTIN = [
    ("RFC1918_OR_TAILSCALE_IP", re.compile(r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})\b")),
    ("USER_HOME_PATH", re.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+/")),
    ("CUSTOM_ITEM_URL", re.compile(r"x-[a-z0-9-]+-item://")),
    ("UUID_V4", re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}\b")),
    ("SECRET_PREFIX", re.compile(r"(?:sk-ant-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{16,}|ghp_[0-9A-Za-z]{16,}|github_pat_[0-9A-Za-z_]{16,}|xoxb-[0-9A-Za-z-]{12,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)")),
]
BUILTIN_PATTERNS = [(name, rx, ()) for name, rx in _BUILTIN]


# A rule is (name, compiled pattern, allowed directories). A hit in a file whose
# repo-relative path starts with an allowed directory is excused; a hit with no
# file path (commit message, author line, git log header) is never excused.
Rule = Tuple[str, "re.Pattern[str]", Tuple[str, ...]]

ALLOW_MARK = " @allow "


def parse_allow_dir(raw: str, path: Path) -> str:
    d = raw.strip()
    parts = d.split("/")
    if (
        not d
        or not d.endswith("/")
        or d.startswith("/")
        or any(part in ("", ".", "..") for part in parts[:-1])
        or "\\" in d
    ):
        raise ValueError(f"FAIL_CLOSED: bad @allow directory {raw!r} in {path} (need a relative folder ending in /)")
    return d


def load_blocklist(path: Path) -> list[Rule]:
    if not path.is_file():
        raise FileNotFoundError(f"FAIL_CLOSED: blocklist not found: {path}")
    rules: list[Rule] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        allows: list[str] = []
        if line.endswith(" @allow") or line == "@allow":
            raise ValueError(f"FAIL_CLOSED: @allow with no directory in {path}")
        if ALLOW_MARK in line:
            line, _, rest = line.partition(ALLOW_MARK)
            line = line.strip()
            for clause in rest.split(ALLOW_MARK):
                allows.append(parse_allow_dir(clause, path))
        if not line or line == "@allow":
            raise ValueError(f"FAIL_CLOSED: @allow with no pattern in {path}")
        if line.startswith("regex:"):
            pat = line[6:].strip()
            rules.append((f"BLOCKLIST:{pat}", re.compile(pat, re.IGNORECASE), tuple(allows)))
        else:
            rules.append((f"BLOCKLIST:{line}", re.compile(rf"\b{re.escape(line)}\b", re.IGNORECASE), tuple(allows)))
    if not rules:
        raise ValueError(f"FAIL_CLOSED: blocklist is empty: {path}")
    return rules


def excused(rel_path: Optional[str], allows: Tuple[str, ...]) -> bool:
    return rel_path is not None and any(rel_path.startswith(d) for d in allows)


def scan_line(label: str, line: str, rel_path: Optional[str], patterns: list[Rule]) -> list[str]:
    hits: list[str] = []
    for name, rx, allows in patterns:
        if rx.search(line) and not excused(rel_path, allows):
            hits.append(f"{label} [{name}]")
    return hits


def scan_text(label: str, text: str, patterns: list[Rule], rel_path: Optional[str] = None) -> list[str]:
    hits: list[str] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        hits.extend(scan_line(f"{label}:{line_no}", line, rel_path, patterns))
    return hits


_C_ESCAPES = {"a": 7, "b": 8, "t": 9, "n": 10, "v": 11, "f": 12, "r": 13, '"': 34, "\\": 92}


def unquote_c(token: str) -> Optional[str]:
    """Decode one git C-quoted path ("...") into text; None if malformed."""
    if len(token) < 2 or not (token.startswith('"') and token.endswith('"')):
        return None
    body = token[1:-1]
    out = bytearray()
    i = 0
    while i < len(body):
        ch = body[i]
        if ch != "\\":
            out.extend(ch.encode("utf-8"))
            i += 1
            continue
        if i + 1 >= len(body):
            return None
        nxt = body[i + 1]
        if nxt in _C_ESCAPES:
            out.append(_C_ESCAPES[nxt])
            i += 2
        elif body[i + 1:i + 4].isdigit() and len(body[i + 1:i + 4]) == 3:
            out.append(int(body[i + 1:i + 4], 8) & 0xFF)
            i += 4
        else:
            return None
    return out.decode("utf-8", errors="replace")


def strip_prefix(path: str, prefix: str) -> Optional[str]:
    return path[len(prefix):] if path.startswith(prefix) else None


def path_from_diff_git(rest: str) -> Optional[str]:
    """Path from `diff --git a/X b/X` (renames are off, so both sides match)."""
    if rest.startswith('"'):
        end = 1
        while end < len(rest):
            if rest[end] == "\\":
                end += 2
                continue
            if rest[end] == '"':
                break
            end += 1
        second = rest[end + 2:]
        b_side = unquote_c(second) if second.startswith('"') else second
        return strip_prefix(b_side, "b/") if b_side else None
    if len(rest) % 2 == 0:
        return None
    n = (len(rest) - 5) // 2
    a_side, b_side = rest[: n + 2], rest[n + 3:]
    if rest[n + 2] != " " or strip_prefix(a_side, "a/") is None or strip_prefix(b_side, "b/") != a_side[2:]:
        return None
    return a_side[2:]


def path_from_marker(rest: str, prefix: str) -> Optional[str]:
    """Path from a `--- a/X` or `+++ b/X` line; None for /dev/null."""
    rest = rest.rstrip("\t")
    if rest == "/dev/null":
        return None
    if rest.startswith('"'):
        decoded = unquote_c(rest)
        return strip_prefix(decoded, prefix) if decoded else None
    return strip_prefix(rest, prefix)


GIT_HISTORY_CMD = [
    "log", "--all", "-p", "-m", "--no-renames", "--text", "--no-color", "--no-ext-diff",
    "--pretty=medium", "--src-prefix=a/", "--dst-prefix=b/",
]


def scan_git_history(text: str, patterns: list[Rule]) -> list[str]:
    """Scan `git log` output, judging each diff line by the file it belongs to.

    The path is set at each `diff --git` header (refined by its ---/+++ lines)
    and reset to none at each `commit` line, so message and author lines are
    never excused.
    """
    hits: list[str] = []
    path: Optional[str] = None
    in_header = False
    minus_path: Optional[str] = None
    for line_no, line in enumerate(text.splitlines(), 1):
        if line.startswith("commit "):
            path, in_header = None, False
        elif line.startswith("diff --git "):
            path, in_header, minus_path = path_from_diff_git(line[len("diff --git "):]), True, None
        elif in_header and line.startswith("--- "):
            minus_path = path_from_marker(line[4:], "a/")
            path = minus_path or path
        elif in_header and line.startswith("+++ "):
            plus_path = path_from_marker(line[4:], "b/")
            path = plus_path or minus_path or path
        elif in_header and line.startswith("@@"):
            in_header = False
        label = f"git-history:{line_no}" + (f" ({path})" if path else "")
        hits.extend(scan_line(label, line, path, patterns))
    return hits


def iter_repo_files(root: Path) -> list[Path]:
    skip_dirs = {".git", ".2mod1", "__pycache__", ".pytest_cache", "tmp", "overlay", ".claude/skills", ".agents/skills"}
    files: list[Path] = []
    for p in sorted(root.rglob("*")):
        if not p.is_file():
            continue
        rel = str(p.relative_to(root))
        if any(rel == s or rel.startswith(s + "/") for s in skip_dirs):
            continue
        if p.suffix in {".pyc", ".sqlite3", ".png", ".jpg"}:
            continue
        files.append(p)
    return files


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Scan repository and optional git history for leaks.")
    parser.add_argument("--blocklist", help="External blocklist file (fails closed if missing/empty).")
    parser.add_argument("--git-history", action="store_true", help="Also scan git log --all -p -m --no-renames --text.")
    parser.add_argument("--root", default=".", help="Repository root directory.")
    args = parser.parse_args(argv)

    root = Path(args.root).resolve()
    patterns = list(BUILTIN_PATTERNS)
    if args.blocklist:
        try:
            patterns.extend(load_blocklist(Path(args.blocklist)))
        except (FileNotFoundError, ValueError) as exc:
            print(str(exc), file=sys.stderr)
            return 2

    hits: list[str] = []
    for p in iter_repo_files(root):
        text = p.read_text(encoding="utf-8", errors="replace")
        rel = p.relative_to(root).as_posix()
        hits.extend(scan_text(rel, text, patterns, rel_path=rel))

    if args.git_history and (root / ".git").exists():
        proc = subprocess.run(
            ["git", "-C", str(root), *GIT_HISTORY_CMD],
            capture_output=True, text=True, encoding="utf-8", errors="replace",
        )
        if proc.returncode != 0:
            print(f"FAIL_CLOSED: git log failed ({proc.returncode}): {proc.stderr.strip()}", file=sys.stderr)
            return 2
        hits.extend(scan_git_history(proc.stdout, patterns))

    if hits:
        print(f"LEAK_SCRUB_FAIL: {len(hits)} hit(s):")
        for h in hits[:50]:
            print(f"  - {h}")
        return 1

    print(f"LEAK_SCRUB_OK: 0 hits (patterns={len(patterns)}, git_history={args.git_history})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
