#!/usr/bin/env python3
# DTG: 202611180933 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402

WORD_RE = re.compile(r"[a-z0-9_]{3,}")


def match_index_bullets(mem_dir: Path, prompt_text: str, limit: int = 5) -> list[str]:
    tokens = set(WORD_RE.findall(prompt_text.lower()))
    if not tokens or not mem_dir.is_dir():
        return []
    scored: list[tuple[int, str]] = []
    for idx_file in sorted(mem_dir.glob("INDEX_*.md")):
        for line in idx_file.read_text(encoding="utf-8").splitlines():
            s = line.strip()
            if not s.startswith("- "):
                continue
            lwords = set(WORD_RE.findall(s.lower()))
            overlap = len(tokens & lwords)
            if overlap > 0:
                scored.append((overlap, f"[{idx_file.name}] {s}"))
    scored.sort(key=lambda x: -x[0])
    return [item[1] for item in scored[:limit]]


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Match prompt keywords against memory_dir/INDEX_*.md.")
    parser.add_argument("--prompt", default="", help="Prompt text to match.")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args(argv)

    prompt = args.prompt
    if not prompt and not sys.stdin.isatty():
        prompt = sys.stdin.read().strip()

    root, cfg, _ = load_config()
    mem_dir = resolve_path(root, cfg, "memory_dir")
    hits = match_index_bullets(mem_dir, prompt, limit=args.limit)
    if hits:
        print("MEMORY_SIGNPOSTS:")
        for h in hits:
            print(f"  {h}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
