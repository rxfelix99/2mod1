#!/usr/bin/env python3
# DTG: 202612041355 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402
from lib.dtg import validate_dtg_file  # noqa: E402

LINK_RE = re.compile(r"\[[^\]]+\]\(([^)#\s]+)\)")
WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
HEADING_RE = re.compile(r"^#{1,6} .*$", re.MULTILINE)
SHAPE_BIG_BYTES, SHAPE_CURRENT_BYTES = 20000, 3000


def current_block_bytes(text: str) -> int | None:
    """Byte length of the `## Current` block when it is the record's first heading, else None."""
    heads = list(HEADING_RE.finditer(text))
    if not heads or not heads[0].group(0).startswith("## Current"):
        return None
    end = heads[1].start() if len(heads) > 1 else len(text)
    return len(text[heads[0].start():end].encode("utf-8"))


def shape_warnings(mem_dir: Path, big: int = SHAPE_BIG_BYTES, current: int = SHAPE_CURRENT_BYTES) -> list[str]:
    """Warn-only: a record over `big` bytes should open with a `## Current` block of at most `current` bytes."""
    out = []
    for md in sorted(mem_dir.glob("*.md")):
        if md.name == "MEMORY.md" or md.name.startswith("INDEX_"):
            continue
        raw = md.read_bytes()
        if len(raw) <= big:
            continue
        cur = current_block_bytes(raw.decode("utf-8", errors="replace"))
        if cur is None:
            out.append(f"{md.name} is {len(raw)} B with no leading ## Current block")
        elif cur > current:
            out.append(f"{md.name} is {len(raw)} B and its ## Current block is {cur} B (> {current} B)")
    return out


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit memory_dir byte caps, reachability, links, and git cleanliness.")
    parser.add_argument("--since", help="Optional YYYY-MM-DD filter (informational).")
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    caps = cfg.get("caps", {})
    mem_dir = resolve_path(root, cfg, "memory_dir")
    errors: list[str] = []

    if not mem_dir.is_dir():
        print(f"MEMORY_FAIL: missing memory_dir {mem_dir}", file=sys.stderr)
        return 1

    memory_md = mem_dir / "MEMORY.md"
    if not memory_md.is_file():
        errors.append("MISSING_MEMORY_MD")
    else:
        sz = len(memory_md.read_bytes())
        max_sz = int(caps.get("memory_md_max_bytes", 17000))
        if sz > max_sz:
            errors.append(f"MEMORY_MD_CAP: {sz} B > {max_sz} B")

    index_files = sorted(mem_dir.glob("INDEX_*.md"))
    if not index_files:
        errors.append("NO_INDEX_FILES")

    reachable: set[str] = set()
    max_idx_bytes = int(caps.get("index_md_max_bytes", 24000))
    max_bullet_bytes = int(caps.get("index_entry_max_bytes", 400))

    for idx_path in index_files:
        raw = idx_path.read_bytes()
        if len(raw) > max_idx_bytes:
            errors.append(f"INDEX_CAP: {idx_path.name} {len(raw)} B > {max_idx_bytes} B")
        text = raw.decode("utf-8", errors="replace")
        for line_no, line in enumerate(text.splitlines(), 1):
            if line.lstrip().startswith("- ") and len(line.encode("utf-8")) > max_bullet_bytes:
                errors.append(f"BULLET_CAP: {idx_path.name}:{line_no} > {max_bullet_bytes} B")
        for target in LINK_RE.findall(text):
            if target.startswith(("http://", "https://")):
                continue
            if not (mem_dir / target).is_file():
                errors.append(f"BROKEN_LINK: {idx_path.name} -> {target}")
            else:
                reachable.add(target)

    for md in sorted(mem_dir.glob("*.md")):
        if md.name == "MEMORY.md" or md.name.startswith("INDEX_"):
            continue
        ok, _ = validate_dtg_file(md)
        if not ok:
            errors.append(f"DTG_INVALID: {md.name}")
        text = md.read_text(encoding="utf-8")
        if not text.startswith("---\n") or "name:" not in text[:400] or "description:" not in text[:400]:
            errors.append(f"FRONTMATTER_MISSING: {md.name}")
        if md.name not in reachable:
            errors.append(f"UNREACHABLE_RECORD: {md.name} not linked from any INDEX_*.md")
        for wl in WIKILINK_RE.findall(text):
            tgt = wl.split("|", 1)[0].strip()
            if not (mem_dir / f"{tgt}.md").is_file() and not (mem_dir / tgt).is_file():
                errors.append(f"BROKEN_WIKILINK: {md.name} -> [[{tgt}]]")

    if (mem_dir / ".git").exists():
        st = subprocess.run(["git", "-C", str(mem_dir), "status", "--porcelain"], capture_output=True, text=True)
        if st.stdout.strip():
            errors.append(f"MEMORY_GIT_DIRTY: {st.stdout.strip()}")

    for w in shape_warnings(
        mem_dir,
        int(caps.get("record_shape_big_bytes", SHAPE_BIG_BYTES)),
        int(caps.get("record_current_max_bytes", SHAPE_CURRENT_BYTES)),
    ):
        print(f"MEMORY_WARN: shape: {w}")

    if errors:
        for e in errors:
            print(f"MEMORY_FAIL: {e}", file=sys.stderr)
        return 1

    print(f"MEMORY_OK: {len(index_files)} index(es), {len(reachable)} reachable record(s), caps & git clean.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
