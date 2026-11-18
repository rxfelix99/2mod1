#!/usr/bin/env python3
# DTG: 202611180929 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402

WATCH_RE = re.compile(r"^\*\*On watch:\s*(.+?)\*\*$", re.MULTILINE)


def scan_watch_markers(root: Path, marker_file: Path) -> list[tuple[Path, str]]:
    hits: list[tuple[Path, str]] = []
    candidates = [root / "AGENTS.md"]
    if marker_file not in candidates:
        candidates.append(marker_file)
    for path in candidates:
        if not path.is_file():
            continue
        text = path.read_text(encoding="utf-8")
        for m in WATCH_RE.finditer(text):
            hits.append((path, m.group(1).strip()))
    return hits


def resolve_agent_alias(token: str, cfg: dict) -> str | None:
    agents = cfg.get("agents", {})
    a_name = agents.get("exec_a_name", "Solon")
    b_name = agents.get("exec_b_name", "Scipio")
    low = token.strip().lower()
    if low in {"none", "off"}:
        return "none"
    if low in {"exec_a", a_name.lower()}:
        return a_name
    if low in {"exec_b", b_name.lower()}:
        return b_name
    return None


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Read or update 2mod1 watch state.")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--status", action="store_true", help="Print current watch status.")
    group.add_argument("--set", dest="set_target", help="Set watch to exec_a, exec_b, or none.")
    group.add_argument("--check-writer", dest="check_writer", help="Exit 0 if agent may write.")
    args = parser.parse_args(argv)

    root, cfg, overlay_toml = load_config()
    mode = cfg.get("workspace", {}).get("mode", "1mod")
    agents = cfg.get("agents", {})
    a_name = agents.get("exec_a_name", "Solon")
    b_name = agents.get("exec_b_name", "Scipio")
    marker_file = resolve_path(root, cfg, "watch_marker_file")

    hits = scan_watch_markers(root, marker_file)
    if len(hits) > 1:
        paths = ", ".join(str(p.relative_to(root)) for p, _ in hits)
        print(f"DUPLICATE_WATCH_MARKER: found {len(hits)} markers in {paths}", file=sys.stderr)
        return 2

    if args.set_target is not None:
        resolved = resolve_agent_alias(args.set_target, cfg)
        if resolved is None:
            print(f"ERROR: unknown watch target {args.set_target!r}", file=sys.stderr)
            return 1
        marker_file.parent.mkdir(parents=True, exist_ok=True)
        content = (
            "<!-- DTG: 202611180929 -->\n"
            "# Watch State\n\n"
            f"**On watch: {resolved}**\n\n"
            "Load sentinel (probe only; keep as the last line): SENTINEL-WATCH-2mod1w01\n"
        )
        marker_file.write_text(content, encoding="utf-8")
        print(f"watch={resolved} mode={mode}")
        return 0

    if mode == "1mod":
        default_harness = cfg.get("workspace", {}).get("default_harness", "claude")
        active = a_name if default_harness == "agy" else b_name
    else:
        active = hits[0][1] if hits else "none"

    if args.check_writer is not None:
        if overlay_toml is None:
            print("SETUP_REQUIRED: run python3 scripts/setup-2mod1.py before writing to memory/ or projects/", file=sys.stderr)
            return 1
        candidate = resolve_agent_alias(args.check_writer, cfg)
        if candidate is None or candidate == "none":
            print(f"DENIED: unknown or none writer {args.check_writer!r} (active={active})")
            return 1
        if active.lower() == candidate.lower():
            print(f"AUTHORIZED: {candidate} (mode={mode})")
            return 0
        print(f"DENIED: {candidate} is off-watch (active={active}, mode={mode})")
        return 1

    print(f"mode={mode} on_watch={active} marker_file={marker_file.relative_to(root)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
