#!/usr/bin/env python3
# DTG: 202612171526 | STATUS: CURRENT
"""Advisory update check: once per interval, ask the remote you cloned from for its release tags.

Silent when up to date, offline, disabled or unsure; never exits non-zero; changes nothing but one small
state file (`.2mod1/update_check.json`, git-ignored). Network use is one `git ls-remote --tags` against the
configured remote (default `origin`), at most once per `[updates] interval_days`. Disable: `[updates] check = false`.
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)$")
LS_REMOTE_TIMEOUT_S = 5


def _ver(tag: str) -> tuple[int, int, int] | None:
    m = TAG_RE.match(tag)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def _git(root: Path, *args: str, timeout: int = LS_REMOTE_TIMEOUT_S) -> str | None:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="/usr/bin/true", GIT_SSH_COMMAND="ssh -o BatchMode=yes")
    try:
        proc = subprocess.run(["git", "-C", str(root), *args], capture_output=True, text=True, timeout=timeout, env=env)
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout if proc.returncode == 0 else None


def _current(root: Path) -> str | None:
    out = _git(root, "describe", "--tags", "--abbrev=0", "--match", "v[0-9]*")
    tag = out.strip() if out else ""
    return tag if _ver(tag) else None


def _latest_remote(root: Path, remote: str) -> str | None:
    out = _git(root, "ls-remote", "--tags", "--refs", remote)
    if out is None:
        return None
    tags = [ln.split("refs/tags/", 1)[1].strip() for ln in out.splitlines() if "refs/tags/" in ln]
    versions = [t for t in tags if _ver(t)]
    return max(versions, key=lambda t: _ver(t)) if versions else None  # type: ignore[arg-type,return-value]


def _message(current: str, latest: str, remote: str) -> str:
    return (
        f"2MOD1 UPDATE: {latest} is available (this copy is {current}). Tell the user once, in one line. "
        f"To upgrade, from the workspace root: `git pull --ff-only {remote} main`, then "
        "`python3 scripts/setup-2mod1.py` and `python3 scripts/verify-install.py`. "
        "Turn this check off with `[updates] check = false` in 2mod1.toml."
    )


def check(root: Path, cfg: dict, now: float | None = None) -> str | None:
    """The advisory line, or None. Never raises."""
    try:
        upd = cfg.get("updates", {})
        if not upd.get("check", True):
            return None
        remote = str(upd.get("remote", "origin"))
        interval = float(upd.get("interval_days", 7)) * 86400
        now = time.time() if now is None else now
        current = _current(root)
        if current is None:
            return None
        state_path = root / ".2mod1" / "update_check.json"
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
        latest = state.get("latest")
        if now - float(state.get("checked", 0)) >= interval:
            found = _latest_remote(root, remote)
            latest = found or latest  # a failed ask keeps the last known answer
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(json.dumps({"checked": now, "latest": latest}), encoding="utf-8")
        if latest and _ver(latest) and _ver(latest) > _ver(current):  # type: ignore[operator]
            return _message(current, latest, remote)
        return None
    except Exception:  # advisory only: nothing here may break a session
        return None


def main() -> int:
    from lib.config import load_config

    try:
        root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
        msg = check(root, cfg)
        if msg:
            print(msg)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
