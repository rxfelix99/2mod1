#!/usr/bin/env python3
# DTG: 202612180911 | STATUS: CURRENT
"""The state watch (#2mod1_guided_mode spec §7, D19): the detection guarantee behind the best-effort consent
text guard.

Watched: the user-owned files (overlay/2mod1.overlay.toml, the learner profile, every file under
overlay/skills/, overlay/scripts/ and overlay/guidance/) by SHA-256 against the baseline
`.2mod1/state_watch.json`; and the upstream-owned 2mod1.toml by its working-tree difference from HEAD, so a
local edit is reported and an upgrade is not. 2mod1 commands record the paths they change; `guide-user.py
watch accept` records everything as it is now. Standard library only.
"""
from __future__ import annotations

import hashlib
import json
import os
import subprocess
from pathlib import Path
from typing import Any

from lib.guidance import _atomic_write, profile_path

WATCHED_DIRS = ("skills", "scripts", "guidance")
SKIP_PARTS = {"__pycache__", ".DS_Store", ".git"}
PROFILE_LABEL = ".2mod1/learner_profile.json"
TOML_LABEL = "2mod1.toml"
STARTED = "State watch started: changes from now on are reported."
MAX_BYTES = 600


def baseline_path(root: Path) -> Path:
    env = os.environ.get("TWOMOD1_STATE_WATCH", "").strip()
    return Path(env) if env else root / ".2mod1" / "state_watch.json"


def _sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def _overlay(root: Path, cfg: dict[str, Any]) -> Path:
    from lib.config import resolve_overlay_root
    return resolve_overlay_root(root, cfg)


def snapshot(root: Path, cfg: dict[str, Any]) -> dict[str, str]:
    """Label -> SHA-256 of every watched user-owned file that exists now."""
    ovl = _overlay(root, cfg)
    out: dict[str, str] = {}
    toml = ovl / "2mod1.overlay.toml"
    if toml.is_file():
        out["overlay/2mod1.overlay.toml"] = _sha(toml)
    prof = profile_path(root)
    if prof.is_file():
        out[PROFILE_LABEL] = _sha(prof)
    for name in WATCHED_DIRS:
        folder = ovl / name
        if not folder.is_dir():
            continue
        for p in sorted(folder.rglob("*")):
            if p.is_file() and not (SKIP_PARTS & set(p.parts)) and p.suffix != ".pyc":
                out["overlay/" + p.relative_to(ovl).as_posix()] = _sha(p)
    return out


def toml_changed(root: Path, baseline: dict[str, Any]) -> bool:
    """True if 2mod1.toml differs from HEAD and that exact content was not accepted."""
    path = root / "2mod1.toml"
    try:
        proc = subprocess.run(["git", "-C", str(root), "diff", "--quiet", "HEAD", "--", "2mod1.toml"],
                              capture_output=True, timeout=10)
    except (OSError, subprocess.SubprocessError):
        return False
    if proc.returncode != 1 or not path.is_file():
        return False
    return (baseline.get("accepted") or {}).get(TOML_LABEL) != _sha(path)


def load_baseline(root: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(baseline_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) and isinstance(data.get("files"), dict) else None


def _save(root: Path, files: dict[str, str], accepted: dict[str, str]) -> None:
    _atomic_write(baseline_path(root), json.dumps({"schema": 1, "files": files, "accepted": accepted},
                                                  indent=2, sort_keys=True) + "\n")


def changes(root: Path, cfg: dict[str, Any]) -> tuple[bool, list[str]]:
    """(baseline exists, changed labels): modified, added or removed since the baseline."""
    base = load_baseline(root)
    if base is None:
        return False, []
    now = snapshot(root, cfg)
    old = base["files"]
    changed = sorted(k for k in set(now) | set(old) if now.get(k) != old.get(k))
    if toml_changed(root, base):
        changed.insert(0, TOML_LABEL)
    return True, changed


def _toml_accept(root: Path) -> dict[str, str]:
    path = root / "2mod1.toml"
    return {TOML_LABEL: _sha(path)} if path.is_file() else {}


def accept(root: Path, cfg: dict[str, Any]) -> None:
    """Record every watched file as it is now (the user's own `watch accept`, or the first start)."""
    _save(root, snapshot(root, cfg), _toml_accept(root))


def record(root: Path, cfg: dict[str, Any], labels: list[str]) -> None:
    """After a 2mod1 command: update only the paths it changed, so an unrelated hand change stays reported.
    Never raises: a failed record means one extra report, not a failed command."""
    try:
        base = load_baseline(root)
        if base is None:
            return
        now = snapshot(root, cfg)
        files = dict(base["files"])
        for label in labels:
            for key in [k for k in set(now) | set(files) if k == label or k.startswith(label.rstrip("/") + "/")]:
                if key in now:
                    files[key] = now[key]
                else:
                    files.pop(key, None)
        _save(root, files, dict(base.get("accepted") or {}))
    except Exception:
        return


def report(changed: list[str], harness: str = "claude") -> str:
    shown = ", ".join(f"`{c}`" for c in changed[:3])
    more = f" and {len(changed) - 3} more" if len(changed) > 3 else ""
    text = (f"Changed since the last 2mod1 command: {shown}{more}. If you made this change, run "
            "`python3 scripts/guide-user.py watch accept`; if not, look at it before continuing.")
    return text.encode()[:MAX_BYTES - 80].decode(errors="ignore")


def session_start(root: Path, cfg: dict[str, Any], harness: str = "claude") -> str | None:
    """The text to show at a session's start: the start notice once, or the report, or None."""
    exists, changed = changes(root, cfg)
    if not exists:
        accept(root, cfg)
        return STARTED
    return report(changed, harness) if changed else None
