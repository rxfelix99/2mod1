#!/usr/bin/env python3
# DTG: 202612180911 | STATUS: CURRENT
"""The consent ask (#2mod1_guided_mode spec §7, D13, D19): which Bash commands get the harness's own
permission prompt before they run.

Any command whose text names guide-user.py or setup-2mod1.py gets the ask, wherever the name sits (chained,
inside `python -c`, `bash -c` or `xargs`, or as a plain argument), except a single simple command that runs
a read-only subcommand. A command that names a protected path together with a write form also gets the ask
(best effort: no text check sees through every indirection; the state watch is the guarantee).
At both guidance levels; a headless run turns the ask into a deny (the caller does that).
"""
from __future__ import annotations

import re
import shlex

SCRIPT_RE = re.compile(r"(guide-user\.py|setup-2mod1\.py)")
COMPOUND_RE = re.compile(r"&&|\|\||[;|&<>`\n]|\$\(")
PYTHON_RE = re.compile(r"^(?:.*/)?python3?(?:\.\d+)?$")
LESSON_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")
READ_ONLY = {("level",), ("help",), ("name",), ("name", "show"), ("profile",), ("profile", "show"),
             ("lesson", "list"), ("pack",), ("pack", "list"), ("watch",), ("watch", "status"), ("advice",),
             ("--help",), ("-h",)}
WHAT = {
    "level": "the [guidance] table of overlay/2mod1.overlay.toml",
    "help": "the [guidance] table of overlay/2mod1.overlay.toml",
    "mute": "your learner profile (.2mod1/learner_profile.json)",
    "unmute": "your learner profile (.2mod1/learner_profile.json)",
    "lesson": "your learner profile (.2mod1/learner_profile.json)",
    "name": "your learner profile (.2mod1/learner_profile.json)",
    "profile": "your learner profile (.2mod1/learner_profile.json)",
    "pack": "overlay/skills and overlay/scripts (then sync-skills.py re-renders the skills)",
    "watch": "the state-watch baseline (.2mod1/state_watch.json)",
}
GENERIC = ("runs a 2mod1 command that can change your settings (overlay/2mod1.overlay.toml), your learner "
           "profile or your overlay")
WRITE_FORM_RE = re.compile(r"(?<![0-9&])>>?(?!&)|\btee\b|\bcp\b|\bmv\b|\brm\b|\bsed\s+(?:-[a-zA-Z]*\s+)*-i|"
                           r"\bsed\s+-i|\btouch\b|\btruncate\b|\bln\b")


def _tokens(cmd: str) -> list[str] | None:
    if COMPOUND_RE.search(cmd):
        return None
    try:
        words = shlex.split(cmd)
    except ValueError:
        return None
    if words and PYTHON_RE.match(words[0]):
        words = words[1:]
    return words or None


def _read_only(words: list[str]) -> bool:
    script, rest = words[0], tuple(words[1:])
    if script.endswith("setup-2mod1.py"):
        return rest == ("--check",)
    if not script.endswith("guide-user.py"):
        return False
    if rest in READ_ONLY:
        return True
    return len(rest) == 3 and rest[:2] == ("lesson", "show") and bool(LESSON_ID_RE.match(rest[2])) or (
        len(rest) == 2 and rest[0] == "advice" and bool(LESSON_ID_RE.match(rest[1])))


def consent_reason(cmd: str) -> str | None:
    """CONSENT_ASK reason for a command that runs (or names) a 2mod1 changing command, else None."""
    if not SCRIPT_RE.search(cmd or ""):
        return None
    words = _tokens(cmd)
    if words and _read_only(words):
        return None
    what = GENERIC
    if words and words[0].endswith("guide-user.py") and len(words) > 1 and words[1] in WHAT:
        what = "changes " + WHAT[words[1]]
    elif words and words[0].endswith("setup-2mod1.py"):
        what = "changes your overlay (overlay/), its settings and the generated skills"
    return f"CONSENT_ASK: this command {what}. Allow it only if you asked for this change."


def protected_write_reason(cmd: str, patterns: list[str]) -> str | None:
    """CONSENT_ASK reason for a Bash command that names a protected path with a write form, else None."""
    if not cmd or not WRITE_FORM_RE.search(cmd):
        return None
    for prot in patterns:
        if not prot:
            continue
        hit = prot in cmd or (prot.endswith("/") and re.search(
            rf"(?:^|[\s/'\"=]){re.escape(prot.rstrip('/'))}(?:\s|/|$|['\"])", cmd))
        if hit:
            return (f"CONSENT_ASK: this command may write a protected path ({prot}), which 2mod1 commands or you "
                    "change by hand. Allow it only if you asked for this change.")
    return None
