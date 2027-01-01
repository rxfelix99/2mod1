#!/usr/bin/env python3
# DTG: 202612221334 | STATUS: CURRENT
"""Two PreToolUse gates used by scripts/check-hard-stops.py.

1. Unbounded search guard: deny a recursive grep, an rg or a find that would walk the whole disk, a mounted
   volume, /Users or the home directory. Those walks reach agent state (transcripts, caches) and backups and
   can hang a session for minutes. Bounded forms pass: a named subdirectory, `--include` on grep,
   `--max-depth`/`-d` on rg, `-maxdepth` on find, or input piped in.
2. INDEX_method read gate: the session's first call that may change something (a shell command, a file
   write, a mutating MCP tool) is refused until memory_dir/INDEX_method.md has been read in full. This turns
   the CLAUDE.md / GEMINI.md "Memory Entry Gate" from a rule the agent should remember into a check.

Both gates fail open on any internal error: a broken gate must never stop work it cannot judge.
"""
from __future__ import annotations

import json
import os
import posixpath
import re
import shlex
import tempfile
from pathlib import Path

# ---- 1. unbounded search guard ------------------------------------------------------------------------------

SHELL_PREFIX_WORDS = {"sudo", "env", "command", "nohup", "time", "nice", "exec", "caffeinate", "timeout"}
ASSIGN_WORD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
HEREDOC_RE = re.compile(r"<<-?\s*\\?([\"']?)([\w.-]+)\1")
SEARCH_WORD_RE = re.compile(r"\b(?:grep|egrep|fgrep|ggrep|rg|find)\b")
OPERATORS = {";", "&", "&&", "|", "||", "|&", "(", ")", ";;"}

GREP_BINS = {"grep", "egrep", "fgrep", "ggrep"}
GREP_SHORT_WITH_VALUE = set("efmABCdD")
GREP_LONG_WITH_VALUE = {
    "--regexp", "--file", "--include", "--exclude", "--exclude-from", "--exclude-dir", "--label",
    "--max-count", "--after-context", "--before-context", "--context", "--binary-files", "--devices",
    "--directories", "--color", "--colour",
}
RG_SHORT_WITH_VALUE = set("efgtTmABCEjMrd")
RG_LONG_WITH_VALUE = {
    "--regexp", "--file", "--glob", "--iglob", "--type", "--type-not", "--type-add", "--type-clear",
    "--max-count", "--max-columns", "--max-filesize", "--threads", "--encoding", "--color", "--colors",
    "--after-context", "--before-context", "--context", "--path-separator", "--context-separator",
    "--field-context-separator", "--field-match-separator", "--ignore-file", "--pre", "--pre-glob",
    "--replace", "--dfa-size-limit", "--regex-size-limit", "--sort", "--sortr", "--engine", "--max-depth",
    "--maxdepth", "--hostname-bin",
}

UNBOUNDED_SEARCH_REASON = (
    "UNBOUNDED_SEARCH_DENIED: `{cmd}` would walk {root} without a bound. Such walks reach agent state "
    "(transcripts, caches), mounted volumes and backups, and can hang the session for minutes. Search a "
    "named subdirectory, or bound it: `--include='*.py'` (grep), `--max-depth N` (rg), `-maxdepth N` (find)."
)


def builtin_search_roots() -> set[str]:
    """Paths a search must never walk unbounded: the whole disk, mounted volumes, all users, this user's home."""
    roots = {"/", "/Volumes", "/Users", "/home"}
    home = os.path.expanduser("~")
    if home and home != "~":
        roots.add(posixpath.normpath(home))
    return roots


def _strip_heredoc_bodies(cmd: str) -> str:
    """Drop heredoc bodies so text fed to a program is never read as a command."""
    lines = cmd.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        delims = [m.group(2) for m in HEREDOC_RE.finditer(line)]
        i += 1
        for delim in delims:
            while i < len(lines) and lines[i].strip() != delim:
                i += 1
            i += 1
    return "\n".join(out)


SHELL_FEEDERS = {"sh", "bash", "zsh", "dash", "ksh", "fish", "ssh"}


def strip_data_heredocs(cmd: str) -> str:
    """Drop heredoc bodies that are data (code for python, text for cat); keep a body a shell or ssh will run."""
    lines = cmd.split("\n")
    out: list[str] = []
    i = 0
    while i < len(lines):
        line = lines[i]
        out.append(line)
        delims = [m.group(2) for m in HEREDOC_RE.finditer(line)]
        words = {posixpath.basename(w) for w in re.split(r"[\s;&|()]+", line) if w}
        i += 1
        for delim in delims:
            keep = bool(words & SHELL_FEEDERS)
            while i < len(lines) and lines[i].strip() != delim:
                if keep:
                    out.append(lines[i])
                i += 1
            if keep and i < len(lines):
                out.append(lines[i])
            i += 1
    return "\n".join(out)


def _segments(line: str) -> list[tuple[list[str], bool]]:
    """Split one shell line into (words, piped_in) segments at control operators."""
    lex = shlex.shlex(line, posix=True, punctuation_chars=";&|()")
    lex.whitespace_split = True
    lex.commenters = ""
    segs: list[tuple[list[str], bool]] = []
    words: list[str] = []
    piped = False
    for tok in lex:
        if tok in OPERATORS:
            if words:
                segs.append((words, piped))
            words = []
            piped = tok in {"|", "|&"}
            continue
        words.append(tok)
    if words:
        segs.append((words, piped))
    return segs


def _command_words(words: list[str]) -> list[str]:
    i = 0
    while i < len(words):
        w = words[i]
        base = posixpath.basename(w)
        if ASSIGN_WORD_RE.match(w) or base in SHELL_PREFIX_WORDS:
            i += 1
            # skip option words and a numeric duration that belong to the prefix (`timeout 10`, `nice -n 5`)
            while i < len(words) and (words[i].startswith("-") or re.fullmatch(r"\d+[smhd]?", words[i])):
                i += 1
            continue
        break
    return words[i:]


def _resolve(path: str, cwd: str | None) -> str | None:
    """Lexically resolve a search path; None when it is dynamic ($VAR, glob) or relative with no known cwd."""
    home = os.path.expanduser("~")
    if path == "~" or path.startswith("~/"):
        path = home + path[1:]
    elif path == "$HOME" or path.startswith("$HOME/"):
        path = home + path[5:]
    elif path == "${HOME}" or path.startswith("${HOME}/"):
        path = home + path[7:]
    if "$" in path or any(ch in path for ch in "*?["):
        return None
    if path.startswith("/"):
        return posixpath.normpath(path)
    if not cwd:
        return None
    return posixpath.normpath(posixpath.join(cwd, path))


def _grep_paths(args: list[str]) -> tuple[bool, bool, list[str]]:
    """Return (recursive, bounded, paths) for grep arguments."""
    recursive = bounded = False
    pattern_given = False
    operands: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            operands.extend(args[i + 1:])
            break
        if a.startswith("--"):
            name = a.split("=", 1)[0]
            if name in {"--recursive", "--dereference-recursive"}:
                recursive = True
            if name == "--include":
                bounded = True
            if name == "--directories" and a.endswith("=recurse"):
                recursive = True
            if name in {"--regexp", "--file"}:
                pattern_given = True
            if name in GREP_LONG_WITH_VALUE and "=" not in a:
                if name == "--directories" and i + 1 < len(args) and args[i + 1] == "recurse":
                    recursive = True
                i += 1
        elif a.startswith("-") and len(a) > 1:
            for j, ch in enumerate(a[1:]):
                if ch in "rR":
                    recursive = True
                if ch in GREP_SHORT_WITH_VALUE:
                    if ch in "ef":
                        pattern_given = True
                    rest = a[j + 2:]
                    if ch == "d" and (rest == "recurse" or (not rest and i + 1 < len(args) and args[i + 1] == "recurse")):
                        recursive = True
                    if not rest:
                        i += 1
                    break
        else:
            operands.append(a)
        i += 1
    paths = operands if pattern_given else operands[1:]
    return recursive, bounded, paths


def _rg_paths(args: list[str]) -> tuple[bool, list[str]]:
    """Return (bounded, paths) for rg arguments."""
    bounded = False
    pattern_given = False
    operands: list[str] = []
    i = 0
    while i < len(args):
        a = args[i]
        if a == "--":
            operands.extend(args[i + 1:])
            break
        if a.startswith("--"):
            name = a.split("=", 1)[0]
            if name in {"--max-depth", "--maxdepth"}:
                bounded = True
            if name in {"--regexp", "--file"}:
                pattern_given = True
            if name in RG_LONG_WITH_VALUE and "=" not in a:
                i += 1
        elif a.startswith("-") and len(a) > 1:
            for j, ch in enumerate(a[1:]):
                if ch in RG_SHORT_WITH_VALUE:
                    if ch == "d":
                        bounded = True
                    if ch in "ef":
                        pattern_given = True
                    if not a[j + 2:]:
                        i += 1
                    break
        else:
            operands.append(a)
        i += 1
    paths = operands if pattern_given else operands[1:]
    return bounded, paths


def _find_paths(args: list[str]) -> tuple[bool, list[str]]:
    """Return (bounded, start paths) for find arguments (BSD and GNU leading options skipped)."""
    i = 0
    while i < len(args) and args[i] in {"-H", "-L", "-P", "-E", "-X", "-d", "-s", "-x"}:
        i += 1
    starts: list[str] = []
    while i < len(args) and not (args[i].startswith("-") or args[i] in {"(", "!", ")"}):
        starts.append(args[i])
        i += 1
    bounded = any(a in {"-maxdepth", "-prune"} for a in args)
    return bounded, starts or ["."]


def unbounded_search_trap(cmd: str, cwd: str | None, extra_roots: list[str] | None = None) -> str | None:
    """Return a deny reason when the shell command runs an unbounded search over a guarded root, else None."""
    try:
        if not cmd or not SEARCH_WORD_RE.search(cmd):
            return None
        roots = builtin_search_roots()
        for r in extra_roots or []:
            rr = _resolve(str(r), None)
            if rr:
                roots.add(rr)
        cur = cwd or None
        for line in _strip_heredoc_bodies(cmd).split("\n"):
            try:
                segs = _segments(line)
            except ValueError:
                continue
            for words, piped in segs:
                cw = _command_words(words)
                if not cw:
                    continue
                prog, args = posixpath.basename(cw[0]), cw[1:]
                if prog == "cd":
                    target = args[0] if args else "~"
                    cur = _resolve(target, cur)
                    continue
                if prog in GREP_BINS:
                    recursive, bounded, paths = _grep_paths(args)
                    if not recursive or bounded:
                        continue
                    if not paths:
                        if piped:
                            continue
                        paths = ["."]
                elif prog == "rg":
                    bounded, paths = _rg_paths(args)
                    if bounded:
                        continue
                    if not paths:
                        if piped:
                            continue
                        paths = ["."]
                elif prog == "find":
                    bounded, paths = _find_paths(args)
                    if bounded:
                        continue
                else:
                    continue
                for p in paths:
                    rp = _resolve(p, cur)
                    if rp and rp in roots:
                        shown = " ".join(cw)
                        return UNBOUNDED_SEARCH_REASON.format(cmd=shown[:120], root=rp)
        return None
    except Exception:
        return None


# ---- 2. INDEX_method read gate ------------------------------------------------------------------------------

INDEX_NAME = "INDEX_method.md"
SHELL_TOOLS = {"Bash", "run_command"}
WRITE_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit", "edit_file", "write_file", "replace_file_content",
               "multi_replace_file_content", "write_to_file"}
FULL_READ_TOOLS = {"Read", "view_file", "read_file"}
MCP_READONLY_PREFIXES = ("get_", "list_", "search", "lookup", "read", "query", "extract", "find", "is_",
                         "describe", "classify", "summarize")
_SHELL_META_RE = re.compile(r"[;&|<>`$\\\n(){}]")

INDEX_GATE_REASON = (
    "INDEX_METHOD_READ_GATE: read {path} in full before the first call that may change something "
    "(Memory Entry Gate). Use the Read tool with no offset or limit (`cat` does not count), then retry. "
    "Turn the gate off with `index_method_read_gate = false` under [hard_stops] in overlay/2mod1.overlay.toml."
)


def state_dir() -> Path:
    base = os.environ.get("TWOMOD1_HOOK_STATE_DIR") or str(Path(tempfile.gettempdir()) / "2mod1_hook_state")
    return Path(base)


def _marker(session_id: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", session_id)[:80]
    return state_dir() / f"{safe}.index_method_read"


def _exempt_shell(cmd: str) -> bool:
    """One plain `date` (no -s/--set) or `git [-C dir] status`: read-only, needed before anything else.
    Also the guided tutor's read-only commands (S7 F3): `guide-user.py lesson show` and its kin, alone or
    chained, as the consent ask defines them, so a newcomer's first lesson is not refused."""
    try:
        from lib.consent import read_only_command
        if read_only_command(cmd):
            return True
    except Exception:
        pass
    if not isinstance(cmd, str) or _SHELL_META_RE.search(cmd):
        return False
    try:
        toks = shlex.split(cmd)
    except ValueError:
        return False
    if not toks:
        return False
    if toks[0] == "date":
        return not any(t.startswith("--set") or (t.startswith("-") and not t.startswith("--") and "s" in t[1:])
                       for t in toks[1:])
    if toks[0] == "git":
        rest = toks[1:]
        if len(rest) >= 2 and rest[0] == "-C":
            rest = rest[2:]
        return bool(rest) and rest[0] == "status"
    return False


def is_gated(tool_name: str, tool_input: dict) -> bool:
    if tool_name in WRITE_TOOLS:
        return True
    if tool_name in SHELL_TOOLS:
        return not _exempt_shell(str(tool_input.get("command") or tool_input.get("CommandLine") or ""))
    if tool_name.startswith("mcp__"):
        bare = tool_name.split("__", 2)[-1]
        return not bare.startswith(MCP_READONLY_PREFIXES)
    return False


def _read_range(tool_input: dict) -> tuple[str, int | None, int | None]:
    path = str(tool_input.get("file_path") or tool_input.get("AbsolutePath") or tool_input.get("Path")
               or tool_input.get("path") or "")
    offset, limit = tool_input.get("offset"), tool_input.get("limit")
    start, end = tool_input.get("StartLine"), tool_input.get("EndLine")
    if start and end:
        offset, limit = int(start), int(end) - int(start) + 1
    return path, (int(offset) if offset is not None else None), (int(limit) if limit is not None else None)


def _covers_whole(index_file: Path, offset: int | None, limit: int | None) -> bool:
    if offset is not None and offset > 1:
        return False
    if limit is None:
        return True
    with index_file.open("rb") as fh:
        return limit >= sum(1 for _ in fh)


def observe_index_read(tool_name: str, tool_input: dict, session_id: str, index_file: Path) -> None:
    """Record a full read of INDEX_method.md. PreToolUse runs before the read, and the read cannot fail
    on a file that exists, so recording here is safe and needs no transcript."""
    try:
        if tool_name not in FULL_READ_TOOLS or not session_id or not index_file.is_file():
            return
        path, offset, limit = _read_range(tool_input)
        if not path or os.path.realpath(path) != os.path.realpath(index_file):
            return
        if _covers_whole(index_file, offset, limit):
            m = _marker(session_id)
            m.parent.mkdir(parents=True, exist_ok=True)
            m.touch()
    except Exception:
        pass


def _read_in_transcript(transcript_path: str, index_file: Path) -> bool:
    """True when a Claude Code transcript shows INDEX_method.md returned in full by a Read."""
    want = os.path.realpath(index_file)
    with open(transcript_path, "r", encoding="utf-8", errors="replace") as fh:
        for line in fh:
            if INDEX_NAME not in line or '"totalLines"' not in line:
                continue
            try:
                f = json.loads(line)["toolUseResult"]["file"]
                if os.path.realpath(f["filePath"]) == want and f["startLine"] <= 1 and f["numLines"] >= f["totalLines"]:
                    return True
            except Exception:
                continue
    return False


def index_read_gate(tool_name: str, tool_input: dict, session_id: str, transcript_path: str,
                    index_file: Path, agy: bool) -> str | None:
    """Deny reason when a gated call comes before INDEX_method.md was read in full this session, else None.

    Claude Code: without a readable transcript the gate stays silent (it could not see an earlier read).
    Antigravity: the hook's own marker, written when the read passes through this hook, is the only record.
    """
    try:
        if not session_id or not index_file.is_file() or not is_gated(tool_name, tool_input):
            return None
        if _marker(session_id).exists():
            return None
        if not agy:
            if not (transcript_path and os.path.isfile(transcript_path)):
                return None
            if _read_in_transcript(transcript_path, index_file):
                return None
        d = state_dir()
        d.mkdir(parents=True, exist_ok=True)
        if not os.access(d, os.W_OK | os.X_OK):
            return None  # a later read could not be recorded, so the gate could never open
        return INDEX_GATE_REASON.format(path=index_file)
    except Exception:
        return None
