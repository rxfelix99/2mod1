#!/usr/bin/env python3
# DTG: 202611180933 | STATUS: CURRENT
from __future__ import annotations

import argparse
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="2mod1 hook dispatcher chaining core + overlay hooks.")
    parser.add_argument(
        "event",
        choices=["session_start", "user_prompt_submit", "pre_invocation", "pre_tool_use"],
    )
    parser.add_argument("--harness", choices=["claude", "agy"], required=True)
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    stdin_data = ""
    if not sys.stdin.isatty():
        stdin_data = sys.stdin.read()

    core_map = {
        "session_start": [
            [sys.executable, str(root / "scripts" / "watch.py"), "--status"],
            [sys.executable, str(root / "scripts" / "check-quota.py"), "--status"],
        ],
        "user_prompt_submit": [
            [sys.executable, str(root / "scripts" / "check-dtg-stamps.py")],
            [sys.executable, str(root / "scripts" / "retrieve-prompt-memories.py")],
        ],
        "pre_invocation": [
            [sys.executable, str(root / "scripts" / "check-dtg-stamps.py")],
            [sys.executable, str(root / "scripts" / "retrieve-prompt-memories.py")],
        ],
        "pre_tool_use": [
            [sys.executable, str(root / "scripts" / "check-hard-stops.py")],
        ],
    }

    for cmd in core_map[args.event]:
        proc = subprocess.run(cmd, cwd=str(root), input=stdin_data, capture_output=True, text=True)
        if proc.stdout:
            sys.stdout.write(proc.stdout)
        if proc.returncode != 0:
            if proc.stderr:
                sys.stderr.write(proc.stderr)
            return proc.returncode

    overlay_cmds = cfg.get("hooks", {}).get(args.event, [])
    for entry in overlay_cmds:
        p = Path(entry)
        if not p.is_absolute():
            p = root / p
        run_cmd = [sys.executable, str(p)] if p.suffix == ".py" else [str(p)]
        proc = subprocess.run(run_cmd, cwd=str(root), input=stdin_data, capture_output=True, text=True)
        if proc.stdout:
            sys.stdout.write(proc.stdout)
        if proc.returncode != 0:
            if proc.stderr:
                sys.stderr.write(proc.stderr)
            return proc.returncode

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
