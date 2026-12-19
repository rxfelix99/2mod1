#!/usr/bin/env python3
# DTG: 202612181617 | STATUS: CURRENT
from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402


def _find_deny(text: str) -> dict | None:
    """Return the first `{"decision": "deny", ...}` object in `text` (whole text or one line), else None."""
    candidates = [text.strip()] + [ln.strip() for ln in text.splitlines()]
    for cand in candidates:
        try:
            obj = json.loads(cand)
        except (ValueError, TypeError):
            continue
        if isinstance(obj, dict) and obj.get("decision") == "deny":
            return obj
    return None


def agy_inject_document(outputs: list[str]) -> str:
    """One `{"injectSteps": [...]}` document carrying every hook's output, or "" when there is none.

    Antigravity drops plain text printed by a PreInvocation hook: only an injectSteps document reaches
    the model. A hook that already printed such a document keeps its steps; plain text becomes one
    ephemeralMessage step.
    """
    steps: list[dict] = []
    plain: list[str] = []
    for out in outputs:
        text = out.strip()
        if not text:
            continue
        try:
            obj = json.loads(text)
        except ValueError:
            obj = None
        if isinstance(obj, dict) and isinstance(obj.get("injectSteps"), list):
            steps.extend(s for s in obj["injectSteps"] if isinstance(s, dict))
        else:
            plain.append(out.rstrip("\n"))
    if plain:
        steps.append({"ephemeralMessage": "\n".join(plain)})
    return json.dumps({"injectSteps": steps}) if steps else ""


def _run_agy_pre_tool_use(root: Path, cfg: dict, stdin_data: str) -> int:
    """Antigravity reads one decision document: the first deny, else the core's ask.

    Anything else an overlay script prints goes to stderr, so it cannot make the answer malformed
    (agy lets a call through on malformed output).
    """
    core = subprocess.run([sys.executable, str(root / "scripts" / "check-hard-stops.py")], cwd=str(root),
                          input=stdin_data, capture_output=True, text=True)
    deny = _find_deny(core.stdout)
    if deny is not None:
        print(json.dumps(deny))
        return 0
    if core.returncode != 0:
        sys.stdout.write(core.stdout)
        sys.stderr.write(core.stderr)
        return core.returncode
    core_ask: dict = {"decision": "ask"}
    try:
        parsed = json.loads(core.stdout)
        if isinstance(parsed, dict) and parsed.get("decision") == "ask":
            core_ask = parsed  # keeps an advisory `reason`
    except ValueError:
        pass
    for entry in cfg.get("hooks", {}).get("pre_tool_use", []):
        p = Path(entry)
        if not p.is_absolute():
            p = root / p
        run_cmd = [sys.executable, str(p)] if p.suffix == ".py" else [str(p)]
        proc = subprocess.run(run_cmd, cwd=str(root), input=stdin_data, capture_output=True, text=True)
        deny = _find_deny(proc.stdout)
        if deny is not None:
            print(json.dumps(deny))
            return 0
        if proc.stdout:
            sys.stderr.write(proc.stdout)
        if proc.returncode != 0:
            if proc.stderr:
                sys.stderr.write(proc.stderr)
            return proc.returncode
    print(json.dumps(core_ask))
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="2mod1 hook dispatcher chaining core + overlay hooks.")
    parser.add_argument(
        "event",
        choices=["session_start", "user_prompt_submit", "pre_invocation", "pre_tool_use"],
    )
    parser.add_argument("--harness", choices=["claude", "agy"], required=True)
    args = parser.parse_args(argv)

    root, cfg, _ = load_config(Path(__file__).resolve().parents[1])  # the repo, whatever the session cwd
    stdin_data = ""
    if not sys.stdin.isatty():
        stdin_data = sys.stdin.read()

    if args.harness == "agy" and args.event == "pre_tool_use":
        return _run_agy_pre_tool_use(root, cfg, stdin_data)

    core_map = {
        "session_start": [
            [sys.executable, str(root / "scripts" / "watch.py"), "--status"],
            [sys.executable, str(root / "scripts" / "check-quota.py"), "--status"],
            [sys.executable, str(root / "scripts" / "check-update.py")],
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

    # Antigravity drops plain PreInvocation text, so on that path the output is collected and sent
    # as one injectSteps document at the end; every other path streams plain text as before.
    collect = args.harness == "agy" and args.event == "pre_invocation"
    collected: list[str] = []

    def emit(text: str) -> None:
        if collect:
            collected.append(text)
        else:
            sys.stdout.write(text)

    def flush() -> None:
        doc = agy_inject_document(collected) if collect else ""
        if doc:
            print(doc)

    for cmd in core_map[args.event]:
        proc = subprocess.run(cmd, cwd=str(root), input=stdin_data, capture_output=True, text=True)
        if proc.stdout:
            emit(proc.stdout)
        if proc.returncode != 0:
            flush()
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
            emit(proc.stdout)
        if proc.returncode != 0:
            flush()
            if proc.stderr:
                sys.stderr.write(proc.stderr)
            return proc.returncode

    flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
