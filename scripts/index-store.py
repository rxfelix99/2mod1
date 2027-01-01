#!/usr/bin/env python3
# DTG: 202701010156 | STATUS: CURRENT
from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import sqlite3
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_overlay_root, resolve_path  # noqa: E402
from lib.dtg import extract_dtg_from_text  # noqa: E402

TAG_RE = re.compile(r"(?:^|\s)(::[A-Za-z0-9_]+|%[A-Za-z0-9_]+|##[A-Za-z0-9_]+)")


def iter_markdown_files(root: Path, cfg: dict) -> list[Path]:
    dirs = [
        root / "docs",
        resolve_path(root, cfg, "memory_dir"),
        resolve_path(root, cfg, "projects_dir"),
        resolve_overlay_root(root, cfg),
    ]
    seen: set[Path] = set()
    files: list[Path] = []
    for d in dirs:
        if not d.is_dir():
            continue
        for p in sorted(d.rglob("*.md")):
            if not p.is_file():  # a dangling link, or a file removed during the walk
                continue
            rp = p.resolve()
            if rp not in seen:
                seen.add(rp)
                files.append(p)
    return files


def _rel(path: Path, root: Path) -> str:
    """The path from the workspace, or the full path for an overlay kept outside it ($TWOMOD1_OVERLAY)."""
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def extract_title(text: str, fallback: str) -> str:
    for line in text.splitlines():
        s = line.strip()
        if s.startswith("# "):
            return s[2:].strip()
    return fallback


def rebuild_index(root: Path, cfg: dict) -> tuple[Path, int]:
    """Build beside the live index, then swap: another session's search never meets a missing or partial one."""
    db_path = resolve_path(root, cfg, "fts_db_path")
    db_path.parent.mkdir(parents=True, exist_ok=True)
    new_path = db_path.with_name(f"{db_path.name}.{os.getpid()}.new")
    try:
        new_path.unlink(missing_ok=True)
        count = _build(new_path, root, cfg)
        os.replace(new_path, db_path)
    finally:
        new_path.unlink(missing_ok=True)
    return db_path, count


def _build(db_path: Path, root: Path, cfg: dict) -> int:
    conn = sqlite3.connect(str(db_path))
    try:
        conn.execute(
            "CREATE VIRTUAL TABLE docs_fts USING fts5("
            "relpath, title, tags, dtg, body, tokenize='porter unicode61')"
        )
        conn.execute(
            "CREATE TABLE docs_meta("
            "relpath TEXT PRIMARY KEY, sha256 TEXT, mtime REAL, bytes INTEGER)"
        )
        files = iter_markdown_files(root, cfg)
        for path in files:
            raw = path.read_bytes()
            text = raw.decode("utf-8", errors="replace")
            rel = _rel(path, root)
            title = extract_title(text, path.stem)
            tags = " ".join(sorted(set(TAG_RE.findall(text))))
            dtg = extract_dtg_from_text(text) or ""
            sha = hashlib.sha256(raw).hexdigest()
            st = path.stat()
            conn.execute(
                "INSERT INTO docs_fts(relpath, title, tags, dtg, body) VALUES (?, ?, ?, ?, ?)",
                (rel, title, tags, dtg, text),
            )
            conn.execute(
                "INSERT INTO docs_meta(relpath, sha256, mtime, bytes) VALUES (?, ?, ?, ?)",
                (rel, sha, st.st_mtime, len(raw)),
            )
        conn.commit()
        return len(files)
    finally:
        conn.close()


def is_stale(db_path: Path, root: Path, cfg: dict) -> bool:
    """True when a file was added, changed or removed since the index was built, or the index cannot be read."""
    try:
        conn = sqlite3.connect(str(db_path))
        try:
            indexed = {r[0]: (r[1], r[2]) for r in conn.execute("SELECT relpath, mtime, bytes FROM docs_meta")}
        finally:
            conn.close()
    except sqlite3.Error:
        return True
    current = {}
    for path in iter_markdown_files(root, cfg):
        st = path.stat()
        current[_rel(path, root)] = (st.st_mtime, st.st_size)
    return current != indexed


def refresh_index(root: Path, cfg: dict) -> None:
    """Rebuild a missing or stale index; a refresh that fails keeps the old index and says so."""
    db_path = resolve_path(root, cfg, "fts_db_path")
    if not db_path.is_file():
        rebuild_index(root, cfg)
        return
    try:
        if is_stale(db_path, root, cfg):
            rebuild_index(root, cfg)
    except (OSError, ValueError, sqlite3.Error) as exc:
        print(f"INDEX_STALE: searched the old index; the refresh failed ({type(exc).__name__}: {exc})", file=sys.stderr)


def search_index(root: Path, cfg: dict, query: str, limit: int = 10) -> list[dict]:
    db_path = resolve_path(root, cfg, "fts_db_path")
    refresh_index(root, cfg)
    conn = sqlite3.connect(str(db_path))
    try:
        rows = conn.execute(
            "SELECT relpath, title, dtg, snippet(docs_fts, 4, '[', ']', '...', 16) "
            "FROM docs_fts WHERE docs_fts MATCH ? ORDER BY rank LIMIT ?",
            (query, limit),
        ).fetchall()
        return [
            {"relpath": r[0], "title": r[1], "dtg": r[2], "snippet": r[3]}
            for r in rows
        ]
    finally:
        conn.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Build or query the 2mod1 SQLite FTS5 index.")
    parser.add_argument("--rebuild", action="store_true", help="Rebuild FTS5 index from Markdown stores.")
    parser.add_argument("--search", help="FTS5 search query string.")
    parser.add_argument("--limit", type=int, default=10, help="Max results to return.")
    parser.add_argument("--json", action="store_true", help="Output search results as JSON.")
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    if args.rebuild or not args.search:
        db_path, count = rebuild_index(root, cfg)
        print(f"FTS5_INDEX_OK: {count} document(s) indexed at {db_path.relative_to(root)}")
        if not args.search:
            return 0

    hits = search_index(root, cfg, args.search, limit=args.limit)
    if args.json:
        print(json.dumps(hits, indent=2))
    else:
        print(f"SEARCH_HITS: {len(hits)}")
        for h in hits:
            print(f"- {h['relpath']} ({h['title']}): {h['snippet']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
