#!/usr/bin/env python3
# DTG: 202612291708 | STATUS: CURRENT
"""Advisory update check: once per interval, ask the remote you cloned from for its release tags.

Silent when up to date, offline or disabled; never exits non-zero; changes nothing but one small state file
(`.2mod1/update_check.json`, git-ignored). A shallow clone with no release tag in its history cannot be compared,
and the notice says so. Network use is one `git ls-remote` (tags and default branch) against the configured
remote (default `origin`), at most once per `[updates] interval_days`. Disable: `[updates] check = false`.
"""
from __future__ import annotations

import json
import os
import re
import signal
import subprocess
import sys
import time
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

TAG_RE = re.compile(r"^v(\d+)\.(\d+)\.(\d+)\Z", re.ASCII)
REMOTE_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*\Z", re.ASCII)
BRANCH_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._/-]*\Z", re.ASCII)  # it goes into a command the agent may run
LS_REMOTE_TIMEOUT_S = 5


def _ver(tag: str) -> tuple[int, int, int] | None:
    m = TAG_RE.match(tag)
    return (int(m.group(1)), int(m.group(2)), int(m.group(3))) if m else None


def _run(argv: list[str], timeout: float, env: dict | None = None) -> str | None:
    """stdout of argv, or None on failure or timeout. The command runs in its own process group, so on a
    timeout a transport helper (ssh, git-remote-https) that inherited the pipes is killed with it."""
    try:
        proc = subprocess.Popen(argv, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL, text=True, env=env,
                                start_new_session=True)
    except OSError:
        return None
    try:
        out, _ = proc.communicate(timeout=timeout)
    except subprocess.TimeoutExpired:
        try:
            os.killpg(proc.pid, signal.SIGKILL)
        except OSError:
            pass
        proc.communicate()
        return None
    return out if proc.returncode == 0 else None


def _git(root: Path, *args: str, timeout: float = LS_REMOTE_TIMEOUT_S) -> str | None:
    env = dict(os.environ, GIT_TERMINAL_PROMPT="0", GIT_ASKPASS="/usr/bin/true", GIT_SSH_COMMAND="ssh -o BatchMode=yes")
    return _run(["git", "-C", str(root), *args], timeout, env)


def _current(root: Path) -> str | None:
    """Highest vX.Y.Z release tag reachable from HEAD (a pre-release or odd tag nearer HEAD cannot shadow it)."""
    out = _git(root, "tag", "--merged", "HEAD", "--list", "v*")
    versions = [t.strip() for t in (out or "").splitlines() if _ver(t.strip())]
    return max(versions, key=lambda t: _ver(t)) if versions else None  # type: ignore[arg-type,return-value]


def _is_shallow(root: Path) -> bool:
    return (_git(root, "rev-parse", "--is-shallow-repository") or "").strip() == "true"


def _ask_remote(root: Path, remote: str) -> tuple[str, str | None] | None:
    """(highest release tag or "" when the remote lists none, default branch or None); None when the ask failed."""
    out = _git(root, "ls-remote", "--symref", remote, "HEAD", "refs/tags/*")
    if out is None:
        return None
    versions: list[str] = []
    branch: str | None = None
    for line in out.splitlines():
        value, _, name = line.partition("\t")
        if name == "HEAD" and value.startswith("ref: refs/heads/"):
            branch = value[len("ref: refs/heads/"):]
        elif name.startswith("refs/tags/") and _ver(name[len("refs/tags/"):]):
            versions.append(name[len("refs/tags/"):])
    latest = max(versions, key=lambda t: _ver(t)) if versions else ""  # type: ignore[arg-type,return-value]
    return latest, branch


def _message(current: str | None, latest: str, remote: str, branch: str | None) -> str:
    """current is None for a shallow clone whose history holds no release tag."""
    if current is None:
        head = (
            "2MOD1 UPDATE CHECK: this copy is a shallow clone with no release tag in its history, so whether it is "
            f"behind {latest} (the newest release tag on remote `{remote}`) cannot be determined. "
            f"Tell the user once, in one line. To find out: `git fetch --unshallow --tags {remote}`. "
        )
    else:
        usable = branch if branch and BRANCH_RE.match(branch) else None
        note = "" if usable else " (BRANCH is the remote's default branch)"
        head = (
            f"2MOD1 UPDATE: remote `{remote}` has release tag {latest} (this copy is {current}). "
            "Tell the user once, in one line. To upgrade, from the workspace root: "
            f"`git pull --ff-only {remote} {usable or 'BRANCH'}`{note}, then "
            "`python3 scripts/setup-2mod1.py` and `python3 scripts/verify-install.py`. "
        )
    return head + (
        f"If `{remote}` is not the 2mod1 repository (your own repository, or a fork with its own tags), its tags "
        "are not 2mod1 releases: set `[updates] remote` to a remote that is. "
        "Turn this check off with `[updates] check = false` in 2mod1.toml."
    )


def check(root: Path, cfg: dict, now: float | None = None) -> str | None:
    """The advisory line, or None. Never raises."""
    try:
        upd = cfg.get("updates", {})
        if not upd.get("check", True):
            return None
        remote = str(upd.get("remote", "origin"))
        if not REMOTE_RE.match(remote):  # a remote name, never an option or a free-text line for the agent's context
            return None
        interval = float(upd.get("interval_days", 7)) * 86400
        now = time.time() if now is None else now
        current = _current(root)
        if current is None and not _is_shallow(root):
            return None
        state_path = root / ".2mod1" / "update_check.json"
        try:
            state = json.loads(state_path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            state = {}
        if not isinstance(state, dict):
            state = {}
        latest = state.get("latest") if isinstance(state.get("latest"), str) else None
        branch = state.get("branch") if isinstance(state.get("branch"), str) else None
        checked = state.get("checked")
        checked = float(checked) if isinstance(checked, (int, float)) and not isinstance(checked, bool) else 0.0
        if now - checked >= interval:
            found = _ask_remote(root, remote)
            if found is not None:  # a failed ask keeps the last known answer; an empty tag list replaces it
                latest, branch = found
            state_path.parent.mkdir(parents=True, exist_ok=True)
            state_path.write_text(json.dumps({"checked": now, "latest": latest, "branch": branch}), encoding="utf-8")
        if latest and _ver(latest) and (current is None or _ver(latest) > _ver(current)):  # type: ignore[operator]
            return _message(current, latest, remote, branch)
        return None
    except Exception:  # advisory only: nothing here may break a session
        return None


def main() -> int:
    try:
        from lib.config import load_config

        root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
        msg = check(root, cfg)
        if msg:
            print(msg)
    except Exception:
        pass
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
