#!/usr/bin/env python3
# DTG: 202611180933 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

BUILTIN_PATTERNS = [
    ("RFC1918_OR_TAILSCALE_IP", re.compile(r"\b(?:192\.168\.\d{1,3}\.\d{1,3}|10\.\d{1,3}\.\d{1,3}\.\d{1,3}|172\.(?:1[6-9]|2\d|3[01])\.\d{1,3}\.\d{1,3}|100\.(?:6[4-9]|[7-9]\d|1[01]\d|12[0-7])\.\d{1,3}\.\d{1,3})\b")),
    ("USER_HOME_PATH", re.compile(r"(?:/Users/|/home/)[A-Za-z0-9._-]+/")),
    ("CUSTOM_ITEM_URL", re.compile(r"x-[a-z0-9-]+-item://")),
    ("UUID_V4", re.compile(r"\b[0-9a-fA-F]{8}-[0-9a-fA-F]{4}-4[0-9a-fA-F]{3}-[89abAB][0-9a-fA-F]{3}-[0-9a-fA-F]{12}\b")),
    ("SECRET_PREFIX", re.compile(r"(?:sk-ant-[A-Za-z0-9_-]{8,}|AIza[0-9A-Za-z_-]{16,}|ghp_[0-9A-Za-z]{16,}|github_pat_[0-9A-Za-z_]{16,}|xoxb-[0-9A-Za-z-]{12,}|-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----)")),
]


def load_blocklist(path: Path) -> list[tuple[str, re.Pattern[str]]]:
    if not path.is_file():
        raise FileNotFoundError(f"FAIL_CLOSED: blocklist not found: {path}")
    rules: list[tuple[str, re.Pattern[str]]] = []
    for raw in path.read_text(encoding="utf-8").splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("regex:"):
            pat = line[6:].strip()
            rules.append((f"BLOCKLIST:{pat}", re.compile(pat, re.IGNORECASE)))
        else:
            rules.append((f"BLOCKLIST:{line}", re.compile(rf"\b{re.escape(line)}\b", re.IGNORECASE)))
    if not rules:
        raise ValueError(f"FAIL_CLOSED: blocklist is empty: {path}")
    return rules


def scan_text(label: str, text: str, patterns: list[tuple[str, re.Pattern[str]]]) -> list[str]:
    hits: list[str] = []
    for line_no, line in enumerate(text.splitlines(), 1):
        for name, rx in patterns:
            if rx.search(line):
                hits.append(f"{label}:{line_no} [{name}]")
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
    parser.add_argument("--git-history", action="store_true", help="Also scan git log --all -p.")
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
        hits.extend(scan_text(str(p.relative_to(root)), text, patterns))

    if args.git_history and (root / ".git").exists():
        proc = subprocess.run(["git", "-C", str(root), "log", "--all", "-p"], capture_output=True, text=True)
        if proc.returncode == 0 and proc.stdout:
            hits.extend(scan_text("git-history", proc.stdout, patterns))

    if hits:
        print(f"LEAK_SCRUB_FAIL: {len(hits)} hit(s):")
        for h in hits[:50]:
            print(f"  - {h}")
        return 1

    print(f"LEAK_SCRUB_OK: 0 hits (patterns={len(patterns)}, git_history={args.git_history})")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
