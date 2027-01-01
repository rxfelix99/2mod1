#!/usr/bin/env python3
# DTG: 202612221412 | STATUS: CURRENT
"""The state watch (#2mod1_guided_mode spec §7, D19): the detection guarantee behind the best-effort consent
text guard.

Watched: the user-owned files (overlay/2mod1.overlay.toml, the learner profile, every file under
overlay/skills/, overlay/scripts/ and overlay/guidance/) by SHA-256 against the baseline
`.2mod1/state_watch.json`; and the upstream-owned 2mod1.toml by its working-tree difference from HEAD, so a
local edit is reported and an upgrade is not. 2mod1 commands record the paths they change; `guide-user.py
watch accept` records everything as it is now.

Every baseline write also writes a copy in the clone's git folder (S7 F2): after the first start, a deleted or
unparseable baseline is reported as missing or damaged, with the changes measured against the copy, and nothing
is re-baselined until the user runs `watch accept`. Only no baseline and no copy is a first start. Standard
library only.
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
BASELINE_LABEL = ".2mod1/state_watch.json"
COPY_NAME = "2mod1_state_watch.json"
ACCEPT_CMD = "python3 scripts/guide-user.py watch accept"


def baseline_path(root: Path) -> Path:
    env = os.environ.get("TWOMOD1_STATE_WATCH", "").strip()
    return Path(env) if env else root / ".2mod1" / "state_watch.json"


def copy_path(root: Path) -> Path:
    """The baseline's copy: beside an overridden baseline (tests), else in the clone's git folder."""
    env = os.environ.get("TWOMOD1_STATE_WATCH", "").strip()
    if env:
        return Path(env).with_name(COPY_NAME)
    try:
        proc = subprocess.run(["git", "-C", str(root), "rev-parse", "--absolute-git-dir"],
                              capture_output=True, text=True, timeout=10)
        if proc.returncode == 0 and proc.stdout.strip():
            return Path(proc.stdout.strip()) / COPY_NAME
    except (OSError, subprocess.SubprocessError):
        pass
    return root / ".2mod1" / COPY_NAME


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


def _read(path: Path) -> tuple[str, dict[str, Any] | None]:
    """("absent" | "damaged" | "ok", data)."""
    try:
        text = path.read_text(encoding="utf-8")
    except FileNotFoundError:
        return "absent", None
    except (OSError, ValueError):
        return "damaged", None
    try:
        data = json.loads(text)
    except ValueError:
        return "damaged", None
    ok = isinstance(data, dict) and isinstance(data.get("files"), dict)
    return ("ok", data) if ok else ("damaged", None)


def load_state(root: Path) -> tuple[str, dict[str, Any] | None]:
    """("ok" | "missing" | "damaged" | "first", the baseline to compare against or None).

    missing or damaged: the baseline is gone or unreadable after a first start; the data, if any, is the copy's.
    first: neither the baseline nor its copy exists."""
    state, data = _read(baseline_path(root))
    if state == "ok":
        return "ok", data
    copy_state, copy = _read(copy_path(root))
    if state == "absent":
        return ("first", None) if copy_state == "absent" else ("missing", copy)
    return "damaged", copy


def load_baseline(root: Path) -> dict[str, Any] | None:
    """The baseline, or its copy when the baseline is missing or damaged; None if neither is readable."""
    return load_state(root)[1]


def _save(root: Path, files: dict[str, str], accepted: dict[str, str]) -> None:
    text = json.dumps({"schema": 1, "files": files, "accepted": accepted}, indent=2, sort_keys=True) + "\n"
    _atomic_write(baseline_path(root), text)
    _atomic_write(copy_path(root), text)


def check(root: Path, cfg: dict[str, Any]) -> tuple[str, list[str]]:
    """(state from load_state, changed labels): modified, added or removed since the baseline or its copy."""
    state, base = load_state(root)
    if base is None:
        return state, []
    now = snapshot(root, cfg)
    old = base["files"]
    changed = sorted(k for k in set(now) | set(old) if now.get(k) != old.get(k))
    if toml_changed(root, base):
        changed.insert(0, TOML_LABEL)
    return state, changed


def changes(root: Path, cfg: dict[str, Any]) -> tuple[bool, list[str]]:
    """(a baseline was ever written, changed labels)."""
    state, changed = check(root, cfg)
    return state != "first", changed


def _toml_accept(root: Path) -> dict[str, str]:
    path = root / "2mod1.toml"
    return {TOML_LABEL: _sha(path)} if path.is_file() else {}


def accept(root: Path, cfg: dict[str, Any]) -> None:
    """Record every watched file as it is now (the user's own `watch accept`, or the first start)."""
    _save(root, snapshot(root, cfg), _toml_accept(root))


def record(root: Path, cfg: dict[str, Any], labels: list[str]) -> None:
    """After a 2mod1 command: update only the paths it changed, so an unrelated hand change stays reported.
    Writes only over an intact baseline: a missing or damaged one stays reported until `watch accept` (review
    C3). Never raises: a failed record means one extra report, not a failed command."""
    try:
        state, base = load_state(root)
        if state != "ok" or base is None:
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


def _short(label: str, limit: int = 100) -> str:
    """A long path keeps its head and tail, so the instruction after the list always fits (S6.1 A7)."""
    if len(label.encode()) <= limit:
        return label
    head = label.encode()[: limit // 2 - 2].decode(errors="ignore")
    tail = label.encode()[-(limit // 2 - 2):].decode(errors="ignore")
    return f"{head}...{tail}"


def _problem_text(problem: str, has_copy: bool) -> str:
    if has_copy:
        return f"The state-watch baseline `{BASELINE_LABEL}` is {problem}; compared with its copy. "
    return (f"The state-watch baseline `{BASELINE_LABEL}` is {problem} and has no copy, so changes cannot be "
            f"listed: look at your settings and overlay, then run `{ACCEPT_CMD}`.")


def report(changed: list[str], harness: str = "claude", problem: str | None = None,
           has_copy: bool = True) -> str:
    """The user-facing report. `problem` ("missing" or "damaged") prefixes the baseline's loss (S7 F2)."""
    if problem and not has_copy:
        return _problem_text(problem, False)
    prefix = _problem_text(problem, True) if problem else ""
    limit = 60 if problem else 100
    if changed:
        shown = ", ".join(f"`{_short(c, limit)}`" for c in changed[:3])
        more = f" and {len(changed) - 3} more" if len(changed) > 3 else ""
        body = (f"Changed since the last 2mod1 command: {shown}{more}. If you made this change, run "
                f"`{ACCEPT_CMD}`; if not, look at it before continuing.")
    else:
        body = f"Nothing else changed. Run `{ACCEPT_CMD}` to write a new baseline."
    return (prefix + body).encode()[:MAX_BYTES - 80].decode(errors="ignore")


def session_start(root: Path, cfg: dict[str, Any], harness: str = "claude") -> str | None:
    """The text to show at a session's start: the start notice once, or the report, or None.

    Writes only at a true first start, or to restore a missing copy of an intact baseline."""
    state, changed = check(root, cfg)
    if state == "first":
        accept(root, cfg)
        return STARTED
    if state in ("missing", "damaged"):
        has_copy = _read(copy_path(root))[0] == "ok"
        return report(changed, harness, problem=state, has_copy=has_copy)
    if _read(copy_path(root))[0] != "ok":
        try:
            _atomic_write(copy_path(root), baseline_path(root).read_text(encoding="utf-8"))
        except OSError:
            pass
    return report(changed, harness) if changed else None
