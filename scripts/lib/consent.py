#!/usr/bin/env python3
# DTG: 202701010110 | STATUS: CURRENT
"""The consent ask (#2mod1_guided_mode spec §7, D13, D19): which Bash commands get the harness's own
permission prompt before they run.

Any command whose text names guide-user.py or setup-2mod1.py gets the ask, wherever the name sits (chained,
inside `python -c`, `bash -c` or `xargs`, or as a plain argument), except a command that runs only
read-only subcommands: one simple command, or a chain of them joined by `;`, `&&`, `||` or a newline, each
optionally sending stderr to `&1` or /dev/null (S7 F4), with a plain-text `echo` allowed between them as a
separator (G2). Anything else in the chain gets the ask. A command that names a protected path together with a write form also gets the ask
(best effort: no text check sees through every indirection; the state watch is the guarantee).
At both guidance levels; a headless run turns the ask into a deny (the caller does that).
"""
from __future__ import annotations

import os
import re
import shlex
from pathlib import Path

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
    "pack": "overlay/skills and overlay/scripts (then scripts/sync-skills.py re-renders the skills)",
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


REPO_SCRIPTS = Path(__file__).resolve().parents[1]


def _is_repo_script(word: str, name: str) -> bool:
    """The repo's own `scripts/<name>`, never a lookalike (S6.1 A5 and its re-review): a relative path must
    normalize to exactly `scripts/<name>` (the agent's commands run from the repo root); an absolute path must
    resolve to this repo's file."""
    w = word.replace("\\", "/")
    if os.path.isabs(w):
        try:
            return Path(w).resolve() == (REPO_SCRIPTS / name).resolve()
        except OSError:
            return False
    norm = os.path.normpath(w)
    return norm == f"scripts/{name}"


def _read_only(words: list[str]) -> bool:
    script, rest = words[0], tuple(words[1:])
    if _is_repo_script(script, "setup-2mod1.py"):
        return rest == ("--check",)
    if not _is_repo_script(script, "guide-user.py"):
        return False
    if rest in READ_ONLY:
        return True
    return len(rest) == 3 and rest[:2] == ("lesson", "show") and bool(LESSON_ID_RE.match(rest[2])) or (
        len(rest) == 2 and rest[0] == "advice" and bool(LESSON_ID_RE.match(rest[1])))


CHAIN_OPS = {";", "&&", "||"}
HARMLESS_REDIRECT = re.compile(r"^2>(?:&[12]|/dev/null)$")
_UNSAFE_RE = re.compile(r"`|\$\(|<\(|>\(")


def _chain_parts(cmd: str) -> list[list[str]] | None:
    """The simple commands of a chain joined only by `;`, `&&`, `||` or newlines, each as its words, with a
    trailing `2>&1`, `2>&2` or `2>/dev/null` dropped; None for anything else (a pipe, a background `&`,
    another redirection, a subshell, a substitution, an empty part)."""
    if not isinstance(cmd, str) or _UNSAFE_RE.search(cmd):
        return None
    parts: list[list[str]] = []
    for line in cmd.split("\n"):
        if not line.strip():
            continue
        try:
            lex = shlex.shlex(line, posix=True, punctuation_chars=True)
            lex.whitespace_split = True
            lex.commenters = ""  # the shell reads `a#;b` as two commands: nothing after a `#` may be skipped
            toks = list(lex)
        except ValueError:
            return None
        cur: list[str] = []
        for tok in toks + [";"]:
            if tok in CHAIN_OPS:
                if not cur:
                    return None
                parts.append(cur)
                cur = []
            elif tok and set(tok) <= set("();<>|&"):
                if tok in (">", ">&") and cur and cur[-1] == "2":
                    cur[-1] = "2" + tok
                else:
                    return None
            elif cur and cur[-1] in ("2>", "2>&"):
                cur[-1] += tok
            else:
                cur.append(tok)
        if not cur and toks and toks[-1] in CHAIN_OPS and toks[-1] != ";":
            return None  # a line ending in && or || continues onto the next: refuse rather than guess
    for words in parts:
        while words and HARMLESS_REDIRECT.match(words[-1]):
            words.pop()
        if not words or any(w.startswith(("2>", ">")) for w in words):
            return None
    return parts or None


# What a separator may print: words with nothing the shell expands, except `$?`.
ECHO_WORD_RE = re.compile(r"^(?:[\w .,:=-]|\$\?)*$")


def _is_separator(words: list[str]) -> bool:
    return words[0] == "echo" and all(ECHO_WORD_RE.match(w) for w in words[1:])


def read_only_command(cmd: str) -> bool:
    """True when the command runs read-only guide-user.py or setup-2mod1.py subcommands and nothing else, apart
    from plain-text `echo` separators."""
    parts = _chain_parts(cmd)
    if not parts:
        return False
    runs = [w for w in parts if not _is_separator(w)]
    if not runs:
        return False
    for words in runs:
        if words and PYTHON_RE.match(words[0]):
            words = words[1:]
        if not words or not _read_only(words):
            return False
    return True


def consent_reason(cmd: str) -> str | None:
    """CONSENT_ASK reason for a command that runs (or names) a 2mod1 changing command, else None."""
    if not SCRIPT_RE.search(cmd or ""):
        return None
    words = _tokens(cmd)
    if (words and _read_only(words)) or read_only_command(cmd):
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
