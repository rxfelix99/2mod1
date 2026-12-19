#!/usr/bin/env python3
# DTG: 202612181653 | STATUS: CURRENT
"""Two zsh traps the PreToolUse hook denies in a shell command (Claude Code `Bash`, Antigravity `run_command`).

macOS runs zsh for local commands and for commands sent over ssh to a Mac, and zsh differs from bash in two
ways that fail without a clear error:

* `$PIPESTATUS` does not exist in zsh; it expands to nothing, so a check built on it passes falsely. zsh's
  array is `$pipestatus` (lowercase, 1-indexed): `${pipestatus[1]}`.
* zsh does not word-split an unquoted expansion, so after `G="git -C dir"`, a command word `$G` runs a
  program literally named "git -C dir" ("command not found"). `${=G}` splits it; an array or a function works.

The third trap is `backtick_trap`: zsh runs a backticked span in an unquoted heredoc body, or in a
double-quoted argument, as a command before the program starts. The body of `python - <<EOF` or the
`-c` argument of `python -c "..."` therefore never reaches python intact.

Python 3.9-compatible (macOS /usr/bin/python3).
"""
from __future__ import annotations

import posixpath
import re

from lib.hook_gates import strip_data_heredocs

# --- Backtick trap -------------------------------------------------------------------------------------
# An unescaped backtick: an odd run of backslashes before it means escaped, an even run does not.
_UNESCAPED_BACKTICK_RE = re.compile(r"(?<!\\)(?:\\\\)*`")
_PYTHON_BIN_RE = re.compile(r"^python(?:\d+(?:\.\d+)*)?$")
_ASSIGN_WORD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
_CMD_PREFIX_WORDS = {"sudo", "env", "command", "nohup", "time", "exec", "nice", "caffeinate", "!"}
_PY_OPTS_WITH_VALUE = {"-W", "-X"}
# Python short flags that take no value: `-uc` and `-Bc` are these flags bundled with -c.
_PY_BUNDLE_C_RE = re.compile(r"^-[bBdEhiIOqRsSuvx]*c")
# Options of the prefix commands (env, sudo, nice, ...) that take a value in the next word.
_PREFIX_OPTS_WITH_VALUE = {"-u", "-g", "-n", "-C", "-p", "-r", "-S", "-t"}
BACKTICK_HEREDOC = "heredoc"
BACKTICK_PYTHON_C = "python_c"


def backtick_trap(cmd) -> str | None:
    """`heredoc` when an unquoted heredoc body holds an unescaped backtick; `python_c` when a python command's
    -c argument is double-quoted and holds one; else None. Fails open: an internal error returns None."""
    try:
        return _scan_backticks(cmd)
    except Exception:
        return None


def _skip_arithmetic(cmd: str, j: int) -> int:
    """Index just past the `))` that closes an arithmetic span whose first `((` ended before j."""
    depth, n = 2, len(cmd)
    while j < n and depth > 0:
        if cmd[j] == "(":
            depth += 1
        elif cmd[j] == ")":
            depth -= 1
        j += 1
    return j


def _heredoc_start(cmd: str, i: int) -> tuple[str, bool, bool, int]:
    """Parse `<<[-]DELIM` at i: (delimiter, strip_tabs, quoted, next index). Delimiter "" when absent."""
    n = len(cmd)
    k = i + 2
    strip = False
    if k < n and cmd[k] == "-":
        strip = True
        k += 1
    while k < n and cmd[k] in " \t":
        k += 1
    chars: list[str] = []
    quoted = False
    while k < n and cmd[k] not in " \t\n;&|<>()":
        ch = cmd[k]
        if ch == "\\":
            quoted = True
            if k + 1 < n:
                chars.append(cmd[k + 1])
            k += 2
        elif ch in "'\"":
            quoted = True
            close = cmd.find(ch, k + 1)
            if close < 0:
                close = n
            chars.append(cmd[k + 1:close])
            k = close + 1
        else:
            chars.append(ch)
            k += 1
    return "".join(chars), strip, quoted, k


def _python_c_backtick(words: list[tuple[str, bool]]) -> bool:
    """True when one command segment is `python* ... -c "<text with a backtick>"`. A word is (text, has an
    unescaped backtick inside double quotes). Words after the first positional belong to the script."""
    k = 0
    seen_prefix = False
    while k < len(words):
        text = words[k][0]
        if text in _CMD_PREFIX_WORDS:
            seen_prefix = True
            k += 1
        elif _ASSIGN_WORD_RE.match(text):
            k += 1
        elif seen_prefix and text == "-":
            k += 1  # `env -` is `env -i`
        elif seen_prefix and text.startswith("-"):
            # A prefix command's option: skip it, and its value when it takes one (`env -u VAR`, `nice -n 10`).
            k += 2 if text in _PREFIX_OPTS_WITH_VALUE else 1
        else:
            break
    if k >= len(words) or not _PYTHON_BIN_RE.match(posixpath.basename(words[k][0])):
        return False
    j = k + 1
    while j < len(words):
        text, dq = words[j]
        m = _PY_BUNDLE_C_RE.match(text)
        if m:
            if m.end() == len(text):
                return j + 1 < len(words) and words[j + 1][1]  # `-c "script"`: the script word
            return dq  # `-c"script"`, attached
        if text == "-" or not text.startswith("-"):
            return False
        j += 2 if text in _PY_OPTS_WITH_VALUE else 1
    return False


def _scan_backticks(cmd) -> str | None:
    if not isinstance(cmd, str) or "`" not in cmd:
        return None
    n = len(cmd)
    i = 0
    pending: list[tuple[str, bool, bool]] = []  # (delimiter, strip_tabs, quoted) of heredocs awaiting bodies
    segments: list[list[tuple[str, bool]]] = [[]]
    word: list[str] = []
    word_dq = False
    in_word = False

    def end_word() -> None:
        nonlocal word, word_dq, in_word
        if in_word:
            segments[-1].append(("".join(word), word_dq))
        word, word_dq, in_word = [], False, False

    def new_segment() -> None:
        end_word()
        segments.append([])

    while i < n:
        c = cmd[i]
        if c == "\n":
            new_segment()
            i += 1
            for delim, strip, quoted in pending:
                while i < n:
                    j = cmd.find("\n", i)
                    line = cmd[i:j] if j >= 0 else cmd[i:]
                    i = j + 1 if j >= 0 else n
                    if (line.lstrip("\t") if strip else line) == delim:
                        break
                    if not quoted and _UNESCAPED_BACKTICK_RE.search(line):
                        return BACKTICK_HEREDOC
            pending = []
            continue
        if c in " \t":
            end_word()
            i += 1
            continue
        if cmd.startswith("$((", i) or cmd.startswith("((", i):
            # Arithmetic: a `<<` here is a left shift, never a heredoc, so skip the whole span.
            i = _skip_arithmetic(cmd, i + (3 if c == "$" else 2))
            in_word = True
            continue
        if c == "#" and not in_word:
            j = cmd.find("\n", i)
            i = n if j < 0 else j
            continue
        if c == "\\":
            if i + 1 < n and cmd[i + 1] == "\n":
                i += 2  # line continuation: the command goes on
                continue
            if i + 1 < n:
                word.append(cmd[i + 1])
            in_word = True
            i += 2
            continue
        if c == "'":
            j = cmd.find("'", i + 1)
            j = n if j < 0 else j
            word.append(cmd[i + 1:j])
            in_word = True
            i = j + 1
            continue
        if c == '"':
            j = i + 1
            while j < n and cmd[j] != '"':
                if cmd[j] == "\\" and j + 1 < n:
                    word.append(cmd[j + 1])
                    j += 2
                    continue
                if cmd[j] == "`":
                    word_dq = True
                word.append(cmd[j])
                j += 1
            in_word = True
            i = j + 1
            continue
        if cmd.startswith("<<<", i):
            # A here-string: `<<<` is one operator and its target is an ordinary word, never a heredoc delimiter.
            end_word()
            i += 3
            continue
        if c == "<" and cmd.startswith("<<", i):
            end_word()
            delim, strip, quoted, nxt = _heredoc_start(cmd, i)
            if delim:
                pending.append((delim, strip, quoted))
                i = nxt
            else:
                i += 2
            continue
        if c in "<>":
            end_word()
            i += 1
            continue
        if c in ";&|()":
            new_segment()
            i += 1
            continue
        word.append(c)
        in_word = True
        i += 1
    end_word()
    for seg in segments:
        if _python_c_backtick(seg):
            return BACKTICK_PYTHON_C
    return None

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
        if cmd.startswith("<<<", i):
            put("   ")  # a here-string: its target is an ordinary word, never a heredoc delimiter
            i += 3
            continue
        if cmd.startswith("<<", i):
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
