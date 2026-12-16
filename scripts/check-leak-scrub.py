#!/usr/bin/env python3
# DTG: 202612160424 | STATUS: CURRENT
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

# `<pattern> @allow <dir>/ [@allow <dir>/ ...]`, whitespace around each keyword.
# "@allow" is reserved: a line holding it in any other form fails closed, since
# a mangled clause would otherwise turn the whole line into a pattern that
# matches nothing and silently stop blocking the word.
ALLOW_SPLIT = re.compile(r"\s+@allow(?:\s+|$)")
ALLOW_DIR = re.compile(r"[A-Za-z0-9_+-][A-Za-z0-9._+-]*(?:/[A-Za-z0-9_+-][A-Za-z0-9._+-]*)*/")


def parse_rule_line(line: str, path: Path) -> tuple[str, tuple[str, ...]]:
    """Split a blocklist line into its pattern text and allowed directories."""
    if "@allow" not in line:
        return line, ()
    parts = ALLOW_SPLIT.split(line)
    pattern, dirs = parts[0].strip(), parts[1:]
    if not pattern or "@allow" in pattern or not dirs:
        raise ValueError(f"FAIL_CLOSED: malformed @allow line in {path}: {line!r} (need '<pattern> @allow <dir>/')")
    for d in dirs:
        if not ALLOW_DIR.fullmatch(d) or any(seg in (".", "..") for seg in d.split("/")):
            raise ValueError(f"FAIL_CLOSED: bad @allow directory {d!r} in {path} (need one relative folder ending in /)")
    return pattern, tuple(dirs)


def load_blocklist(path: Path) -> list[Rule]:
    if not path.is_file():
        raise FileNotFoundError(f"FAIL_CLOSED: blocklist not found: {path}")
    rules: list[Rule] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        line, allows = parse_rule_line(line, path)
        try:
            if line.startswith("regex:"):
                pat = line[6:].strip()
                rules.append((f"BLOCKLIST:{pat}", re.compile(pat, re.IGNORECASE), allows))
            else:
                rules.append((f"BLOCKLIST:{line}", re.compile(rf"\b{re.escape(line)}\b", re.IGNORECASE), allows))
        except re.error as exc:
            raise ValueError(f"FAIL_CLOSED: bad regex in {path}: {line!r} ({exc})") from exc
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
        if ch == '"':
            return None
        if ch != "\\":
            out.extend(ch.encode("utf-8"))
            i += 1
            continue
        nxt = body[i + 1:i + 2]
        octal = body[i + 1:i + 4]
        if nxt and nxt in _C_ESCAPES:
            out.append(_C_ESCAPES[nxt])
            i += 2
        elif len(octal) == 3 and all(c in "01234567" for c in octal):
            out.append(int(octal, 8) & 0xFF)
            i += 4
        else:
            return None
    return out.decode("utf-8", errors="replace")


def _quoted_token(text: str) -> Optional[int]:
    """Index just past the closing quote of the C-quoted token text starts with."""
    i = 1
    while i < len(text):
        if text[i] == "\\":
            i += 2
            continue
        if text[i] == '"':
            return i + 1
        i += 1
    return None


def strip_prefix(path: str, prefix: str) -> Optional[str]:
    return path[len(prefix):] if path.startswith(prefix) else None


def path_from_diff_git(rest: str) -> Optional[str]:
    """Path from `diff --git a/X b/X`; None unless both sides name the same X.

    Renames are off, so a well-formed header always names one path twice;
    anything else is left unexcused.
    """
    if rest.startswith('"'):
        end = _quoted_token(rest)
        if end is None or rest[end:end + 1] != " ":
            return None
        a_side, b_side = unquote_c(rest[:end]), unquote_c(rest[end + 1:])
        if a_side is None or b_side is None:
            return None
        a_path, b_path = strip_prefix(a_side, "a/"), strip_prefix(b_side, "b/")
        return a_path if a_path is not None and a_path == b_path else None
    if len(rest) % 2 == 0:
        return None
    n = (len(rest) - 5) // 2
    a_side, b_side = rest[: n + 2], rest[n + 3:]
    if rest[n + 2] != " " or strip_prefix(a_side, "a/") is None or strip_prefix(b_side, "b/") != a_side[2:]:
        return None
    return a_side[2:]


# Every option that changes the shape of the output is pinned, so a user's git
# config (log.diffMerges, diff.noprefix, color.ui, diff.renames, diff.submodule,
# textconv drivers, format.pretty, log.showSignature) cannot change what is parsed.
GIT_HISTORY_CMD = [
    "log", "--all", "-p", "--diff-merges=separate", "--no-renames", "--text", "--no-textconv",
    "--no-color", "--no-ext-diff", "--submodule=short", "--no-show-signature", "--encoding=UTF-8",
    "--pretty=medium", "--src-prefix=a/", "--dst-prefix=b/",
]


def scan_git_history(text: str, patterns: list[Rule]) -> list[str]:
    """Scan `git log` output, judging each diff line by the file it belongs to.

    Lines are split on LF only, as git writes them: a bare CR or other Unicode
    line break inside committed content must not start a line the parser reads
    as a header. The path is set at each `diff --git` header whose two sides
    agree, cleared at any other `diff ` header, and cleared at each `commit`
    line, so message and author lines are never excused.
    """
    hits: list[str] = []
    path: Optional[str] = None
    lines = text.split("\n")
    if lines and lines[-1] == "":
        lines.pop()
    for line_no, line in enumerate(lines, 1):
        if line.startswith("commit "):
            path = None
        elif line.startswith("diff "):
            path = path_from_diff_git(line[len("diff --git "):]) if line.startswith("diff --git ") else None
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


def main(argv: Optional[list[str]] = None) -> int:
    parser = argparse.ArgumentParser(description="Scan repository and optional git history for leaks.")
    parser.add_argument("--blocklist", help="External blocklist file (fails closed if missing/empty).")
    parser.add_argument("--git-history", action="store_true", help="Also scan full history: git log --all -p --diff-merges=separate --no-renames --text.")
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
        # Bytes, decoded here: text mode's universal newlines would turn a bare
        # CR inside committed content into a line break the parser trusts.
        proc = subprocess.run(["git", "-C", str(root), *GIT_HISTORY_CMD], capture_output=True)
        if proc.returncode != 0:
            err = proc.stderr.decode("utf-8", errors="replace").strip()
            print(f"FAIL_CLOSED: git log failed ({proc.returncode}): {err}", file=sys.stderr)
            return 2
        hits.extend(scan_git_history(proc.stdout.decode("utf-8", errors="replace"), patterns))

    if hits:
        print(f"LEAK_SCRUB_FAIL: {len(hits)} hit(s):")
        for h in hits[:50]:
            print(f"  - {h}")
        return 1

    print(f"LEAK_SCRUB_OK: 0 hits (patterns={len(patterns)}, git_history={args.git_history})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
