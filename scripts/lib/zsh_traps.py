#!/usr/bin/env python3
# DTG: 202612141428 | STATUS: CURRENT
"""Two zsh traps the PreToolUse hook denies in a shell command (Claude Code `Bash`, Antigravity `run_command`).

macOS runs zsh for local commands and for commands sent over ssh to a Mac, and zsh differs from bash in two
ways that fail without a clear error:

* `$PIPESTATUS` does not exist in zsh; it expands to nothing, so a check built on it passes falsely. zsh's
  array is `$pipestatus` (lowercase, 1-indexed): `${pipestatus[1]}`.
* zsh does not word-split an unquoted expansion, so after `G="git -C dir"`, a command word `$G` runs a
  program literally named "git -C dir" ("command not found"). `${=G}` splits it; an array or a function works.

Python 3.9-compatible (macOS /usr/bin/python3).
"""
from __future__ import annotations

import re

from lib.hook_gates import strip_data_heredocs

# `$PIPESTATUS` or `${PIPESTATUS...}`; a longer name (`$PIPESTATUSX`) is another variable.
_PIPESTATUS_RE = re.compile(r"\$(?:\{PIPESTATUS\b|PIPESTATUS(?![A-Za-z0-9_]))")
_HEREDOC_START_RE = re.compile(r"<<(-?)\s*\\?([\"']?)([\w.-]+)\2")

# A name being assigned, at a point where an assignment can start: line or command start, or after a
# declaration builtin; earlier assignments on the same command (`X=1 G=...`) may precede it.
_ASSIGN_PREFIX = r"[A-Za-z_][A-Za-z0-9_]*=[^\s;&|()<>]*\s+"
_ASSIGNED_NAME_RE = re.compile(
    r"(?:^|[;&|(\n{]|\b(?:export|local|typeset|declare|readonly)\s+(?:-[A-Za-z]+\s+)?)\s*"
    r"(?:" + _ASSIGN_PREFIX + r")*([A-Za-z_][A-Za-z0-9_]*)=$"
)
# Words that may stand before the command word without being it.
_LEAD_WORDS = r"(?:!|if|elif|while|until|then|do|else|env|command|time|nohup|sudo|exec|nice|caffeinate)"
_COMMAND_START = r"(?:^|[;&|(\n{])\s*(?:" + _LEAD_WORDS + r"\s+(?:-\S*\s+)*)*(?:" + _ASSIGN_PREFIX + r")*"


def pipestatus_trap(cmd: str) -> bool:
    """True if the command expands PIPESTATUS. Data heredocs (fed to python, cat, ...) are not commands."""
    return bool(_PIPESTATUS_RE.search(strip_data_heredocs(cmd)))


def _mask(cmd: str) -> tuple[str, list[int]]:
    """Return (text, spots): cmd with heredoc bodies and comments removed and every quoted string replaced by
    one `Q` (no padding, so `G="a b";x` reads `G=Q;x`); spots holds the text offset of each `Q` whose quoted
    body contained whitespace. Unterminated quotes run to the end."""
    out: list[str] = []
    size = 0
    spots: list[int] = []
    waiting: list[tuple[str, bool]] = []  # heredoc delimiters whose bodies start on the next line
    i, n = 0, len(cmd)

    def put(s: str) -> None:
        nonlocal size
        out.append(s)
        size += len(s)

    while i < n:
        c = cmd[i]
        if c == "\n":
            put(c)
            i += 1
            for delim, tabs in waiting:
                while i < n:
                    end = cmd.find("\n", i)
                    line = cmd[i:] if end < 0 else cmd[i:end]
                    i = n if end < 0 else end + 1
                    if (line.lstrip("\t") if tabs else line) == delim:
                        break
            waiting = []
            continue
        if cmd.startswith("<<", i) and not cmd.startswith("<<<", i):
            m = _HEREDOC_START_RE.match(cmd, i)
            if m:
                waiting.append((m.group(3), m.group(1) == "-"))
                put(" ")
                i = m.end()
                continue
        if c == "\\":
            put("  ")
            i += 2
            continue
        if c in "'\"":
            j = i + 1
            while j < n and cmd[j] != c:
                j += 2 if (c == '"' and cmd[j] == "\\") else 1
            if re.search(r"\s", cmd[i + 1:j]):
                spots.append(size)
            put("Q")
            i = j + 1
            continue
        if c == "#" and (i == 0 or cmd[i - 1] in " \t\n;&|("):
            end = cmd.find("\n", i)
            i = n if end < 0 else end
            continue
        put(c)
        i += 1
    return "".join(out), spots


def varcmd_trap(cmd: str) -> str | None:
    """Name of a variable that was assigned a quoted multi-word value in this command and is then run as a
    command word (`$G` / `${G}`), else None. Quoted text, heredoc bodies and comments never count as an
    assignment; arrays (`G=(...)`), `${=G}`, `"$G"` and `$G` as an argument pass."""
    if "$" not in cmd or "=" not in cmd:
        return None
    text, spots = _mask(cmd)
    names = set()
    for pos in spots:
        m = _ASSIGNED_NAME_RE.search(text[:pos])
        if m:
            names.add(m.group(1))
    if not names:
        return None
    arrays = set(re.findall(r"(?:^|[\s;&|(])([A-Za-z_][A-Za-z0-9_]*)=\(", text))
    arrays |= set(re.findall(r"\b(?:typeset|declare|local)\s+-a\s+([A-Za-z_][A-Za-z0-9_]*)", text))
    for name in sorted(names - arrays):
        use = _COMMAND_START + r"\$(?:%s|\{%s\})(?![A-Za-z0-9_\[}:#%%/@*])" % (name, name)
        if re.search(use, text):
            return name
    return None
