#!/usr/bin/env python3
# DTG: 202612311526 | STATUS: CURRENT
from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_overlay_root, resolve_path  # noqa: E402
from lib.consent import consent_reason, protected_write_reason  # noqa: E402
from lib.hook_gates import index_read_gate, observe_index_read, strip_data_heredocs, unbounded_search_trap  # noqa: E402
from lib.zsh_traps import BACKTICK_HEREDOC, BACKTICK_PYTHON_C, backtick_trap, pipestatus_trap, varcmd_trap  # noqa: E402

_DTG_SPEC = importlib.util.spec_from_file_location("check_dtg_stamps", Path(__file__).resolve().parent / "check-dtg-stamps.py")
_DTG_MOD = importlib.util.module_from_spec(_DTG_SPEC) if _DTG_SPEC and _DTG_SPEC.loader else None
if _DTG_SPEC and _DTG_SPEC.loader and _DTG_MOD is not None:
    _DTG_SPEC.loader.exec_module(_DTG_MOD)

BASH_TOOLS = {"Bash", "run_command"}
WRITE_TOOLS = {"Edit", "Write", "MultiEdit", "edit_file", "write_file", "replace_file_content", "multi_replace_file_content", "write_to_file"}
READ_TOOLS = {"Read", "Grep", "Glob", "read_file", "view_file", "grep_search", "find_by_name", "list_dir"}
BASH_READ_CMD_RE = re.compile(
    r"(?:^|[;|&(]\s*)(?:sudo\s+|env\s+)?(?:cat|head|tail|less|more|grep|egrep|fgrep|rg|ag|ls|find|fd|cp|mv|sed|awk|strings|sqlite3|wc|diff|cmp|xxd|od)\b"
)


SHELL_PREFIX_WORDS = {"sudo", "env", "command", "nohup", "time", "nice", "exec", "caffeinate"}
ASSIGN_WORD_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
OSASCRIPT_WORD_RE = re.compile(r"(?<![\w.-])osascript\b")
HEREDOC_RE = re.compile(r"<<(-?)\s*\\?([\"']?)([\w.-]+)\2")
SSH_OSASCRIPT_REASON = (
    "SSH_OSASCRIPT_DENIED: osascript sent over ssh. The remote Mac's Automation consent prompt has nobody "
    "to answer it, so the call hangs (about 2 minutes) and fails with -1712. Read the state from files, "
    "plists or launchctl instead, or ask the user to run it at that Mac's console."
)
ZSH_PIPESTATUS_REASON = (
    "ZSH_PIPESTATUS: the command expands PIPESTATUS. zsh (macOS, and ssh to a Mac) has no such variable: it "
    "expands empty and any check built on it passes falsely. Use ${pipestatus[1]} (lowercase, 1-indexed). "
    "Naming the word without expanding it (grep -n PIPESTATUS file) is allowed."
)
BACKTICK_REASONS = {
    BACKTICK_HEREDOC: (
        "BACKTICK_HEREDOC: an unquoted heredoc body holds a backtick. zsh runs the backticked text as a command "
        "before the body reaches the program. Fix: quote the delimiter (<<'EOF' instead of <<EOF) so the body is "
        "literal, or pass the value as an argument or environment variable."
    ),
    BACKTICK_PYTHON_C: (
        "BACKTICK_PYTHON_C: a double-quoted python -c argument holds a backtick. zsh runs the backticked text as "
        "a command before python starts. Fix: single-quote the argument, or pass the value as an argument "
        "(sys.argv) or environment variable."
    ),
}
ZSH_VARCMD_REASON = (
    "ZSH_VARIABLE_COMMAND: $NAME holds a multi-word string and is run as a command word. zsh does not "
    "word-split an unquoted expansion, so it looks for a program named by the whole string and fails with "
    "'command not found'. Use ${=NAME} to split it, an array (NAME=(git -C dir); $NAME[@] status), or a "
    "function. If the value is one path containing spaces, quote it: \"$NAME\"."
)


def _first_command_word(segment: str) -> tuple[str, str]:
    """Return (command name, rest) for one shell segment, skipping prefixes, assignments and `timeout N`."""
    words = segment.split()
    k = 0
    while k < len(words):
        w = words[k]
        if w in SHELL_PREFIX_WORDS or ASSIGN_WORD_RE.match(w):
            k += 1
        elif w == "timeout" and k + 1 < len(words):
            k += 2
        else:
            break
    if k >= len(words):
        return "", ""
    return Path(words[k]).name, " ".join(words[k + 1:])


def ssh_osascript_trap(cmd: str) -> bool:
    """True if an ssh call's remote command, or the heredoc fed to it, runs osascript."""
    if "ssh" not in cmd or not OSASCRIPT_WORD_RE.search(cmd):
        return False
    lines = cmd.split("\n")
    for i, line in enumerate(lines):
        for seg in re.split(r"\|\||&&|[;|&]", line):
            name, rest = _first_command_word(seg)
            if name != "ssh":
                continue
            if OSASCRIPT_WORD_RE.search(rest):
                return True
            m = HEREDOC_RE.search(seg)
            if m:
                body = []
                for ln in lines[i + 1:]:
                    if (ln.strip("\t") if m.group(1) else ln) == m.group(3):
                        break
                    body.append(ln)
                if OSASCRIPT_WORD_RE.search("\n".join(body)):
                    return True
    return False


def _extract_target_path(tool_input: dict) -> str:
    return str(
        tool_input.get("file_path")
        or tool_input.get("path")
        or tool_input.get("Path")
        or tool_input.get("TargetFile")
        or tool_input.get("SearchPath")
        or tool_input.get("SearchDirectory")
        or tool_input.get("DirectoryPath")
        or ""
    )


def _path_matches(target_path: str, patterns: list[str]) -> bool:
    if not target_path:
        return False
    t_slash = target_path.rstrip("/") + "/"
    for prot in patterns:
        if not prot:
            continue
        if prot in target_path or (prot.endswith("/") and prot in t_slash):
            return True
    return False


def is_agy_payload(payload: dict) -> bool:
    """Antigravity sends camelCase `toolCall: {name, args}`; Claude Code sends `tool_name`/`tool_input`."""
    return isinstance(payload.get("toolCall"), dict)


def normalize_payload(payload: dict) -> tuple[str, dict, str, str]:
    """Return (tool_name, tool_input, session_id, transcript_path) for either harness."""
    if is_agy_payload(payload):
        tc = payload["toolCall"]
        name = str(tc.get("name") or "").split(":")[-1]
        args = tc.get("args") or {}
        if not isinstance(args, dict):
            args = {}
        if name == "call_mcp_tool":
            name = f"mcp__{args.get('ServerName', '')}__{args.get('ToolName', '')}"
            inner = args.get("Arguments")
            args = inner if isinstance(inner, dict) else {}
        return (name, args, str(payload.get("conversationId") or ""), str(payload.get("transcriptPath") or ""))
    tool_input = payload.get("tool_input", {}) or {}
    return (str(payload.get("tool_name", "")), tool_input if isinstance(tool_input, dict) else {},
            str(payload.get("session_id") or ""), str(payload.get("transcript_path") or ""))


REPO_ROOT = Path(__file__).resolve().parents[1]
OFF_WATCH_REASON = (
    "OFF_WATCH_WRITE_DENIED: {what} is written only by the exec on watch, and {state} (AGENTS.md section I). "
    "Stage the change under tmp/<job>/ for the exec on watch, or ask the user to move the watch. "
    "Your own personality file stays writable."
)


def _index_file(cfg: dict) -> Path:
    return resolve_path(REPO_ROOT, cfg, "memory_dir") / "INDEX_method.md"


def _shared_store(target: str, cfg: dict, cwd: str | None) -> str | None:
    """Name the shared store a path lies in, or None.

    A path counts by its own name, by its real folder plus its name (a linked rule file), and by its real target.
    Names compare without case, because the default macOS file system ignores it.
    """
    path = Path(target).expanduser()
    if not path.is_absolute():
        path = Path(cwd or REPO_ROOT) / path
    forms = [Path(str(p).casefold()) for p in
             (os.path.normpath(path), path.parent.resolve() / path.name, path.resolve())]

    def fold(p: Path) -> Path:
        return Path(str(p.resolve()).casefold())

    memory, rules = fold(resolve_path(REPO_ROOT, cfg, "memory_dir")), fold(REPO_ROOT / ".agents" / "rules")
    laws = {fold(REPO_ROOT) / "agents.md", fold(resolve_overlay_root(REPO_ROOT, cfg)) / "overlay_law.md"}
    if any(memory in p.parents for p in forms):
        return "the shared memory bank"
    if any(p in laws or (p.suffix == ".md" and rules in p.parents) for p in forms):
        return "shared law"
    return None


def off_watch_write_check(tool_name: str, tool_input: dict, cfg: dict, cwd: str | None,
                          agy: bool) -> tuple[str | None, str | None]:
    """2mod mode: (refusal, advisory) for a file-tool write to shared memory or law by an exec not on watch.

    Nobody writes while the marker is `none`, between the two relief steps. When the writer or the marker cannot be
    told, the call passes and the advisory tells the model. Shell commands are not covered.
    """
    target = _extract_target_path(tool_input)
    if tool_name not in WRITE_TOOLS or not target or cfg.get("workspace", {}).get("mode", "1mod") != "2mod":
        return None, None
    try:
        what = _shared_store(target, cfg, cwd)
        if not what:
            return None, None
        from watch import resolve_agent_alias, scan_watch_markers

        agents = cfg.get("agents", {})
        owner = {agents.get("exec_a_harness", "agy"): "exec_a", agents.get("exec_b_harness", "claude"): "exec_b"}
        if set(owner) != {"agy", "claude"}:
            raise ValueError("the two execs are not mapped to one claude and one agy harness")
        hits = scan_watch_markers(REPO_ROOT, resolve_path(REPO_ROOT, cfg, "watch_marker_file"))
        if len(hits) != 1:
            raise ValueError(f"{len(hits)} watch markers found")
        watch = resolve_agent_alias(hits[0][1], cfg)
        me = resolve_agent_alias(owner["agy" if agy else "claude"], cfg)
        if watch is None:
            raise ValueError(f"unknown watch marker {hits[0][1]!r}")
    except Exception as exc:  # a crash here would skip the checks that follow, so pass and say so
        return None, (f"OFF_WATCH_NOT_CHECKED: {type(exc).__name__}: {exc}. Run python3 scripts/watch.py --status and "
                      "write shared memory or law only if you hold the watch.")
    if watch == me:
        return None, None
    state = "nobody is on watch" if watch == "none" else f"the marker names {watch}, not {me}"
    return OFF_WATCH_REASON.format(what=what, state=state), None


def protected_patterns(cfg: dict) -> list[str]:
    """`protected_paths`, plus each `overlay/...` entry mapped to the overlay root actually in use."""
    pats = [p for p in cfg.get("hard_stops", {}).get("protected_paths", []) if isinstance(p, str) and p]
    try:
        ovl = str(resolve_overlay_root(REPO_ROOT, cfg)).rstrip("/")
    except Exception:
        return pats
    extra = [ovl + "/" + p[len("overlay/"):] for p in pats if p.startswith("overlay/")]
    return pats + [e for e in extra if e not in pats]


def consent_check(payload: dict, cfg: dict) -> str | None:
    """CONSENT_ASK reason for a Bash call that changes 2mod1 state (D13, D19), else None; both levels."""
    tool_name, tool_input, _, _ = normalize_payload(payload)
    if tool_name not in BASH_TOOLS:
        return None
    cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
    return consent_reason(cmd) or protected_write_reason(cmd, protected_patterns(cfg))


def check_payload(payload: dict, cfg: dict) -> tuple[bool, str, str | None]:
    hs = cfg.get("hard_stops", {})
    tool_name, tool_input, session_id, transcript_path = normalize_payload(payload)
    index_gate_on = hs.get("index_method_read_gate", True)
    if index_gate_on:
        observe_index_read(tool_name, tool_input, session_id, _index_file(cfg))

    if tool_name in BASH_TOOLS:
        cmd = str(tool_input.get("command") or tool_input.get("CommandLine") or "")
        shell_text = strip_data_heredocs(cmd)  # code fed to python or cat is data, not a command line
        for pat in hs.get("banned_bash_regex", []):
            if re.search(pat, shell_text):
                return False, f"BANNED_BASH_PATTERN: matched {pat!r}", None
        if hs.get("block_ssh_osascript", True) and ssh_osascript_trap(cmd):
            return False, SSH_OSASCRIPT_REASON, None
        if hs.get("block_zsh_traps", True):
            backtick = backtick_trap(cmd)
            if backtick:
                return False, BACKTICK_REASONS[backtick], None
            if pipestatus_trap(cmd):
                return False, ZSH_PIPESTATUS_REASON, None
            var = varcmd_trap(cmd)
            if var:
                return False, ZSH_VARCMD_REASON.replace("NAME", var), None
        if hs.get("block_unbounded_search", True):
            cwd = str(payload.get("cwd") or tool_input.get("Cwd") or "") or None
            search_err = unbounded_search_trap(cmd, cwd, hs.get("unbounded_search_roots", []))
            if search_err:
                return False, search_err, None
        if BASH_READ_CMD_RE.search(cmd):
            for prot in hs.get("protected_read_paths", []):
                if prot and (prot in cmd or (prot.endswith("/") and re.search(rf"(?:^|[\s/'\"=]){re.escape(prot.rstrip('/'))}(?:\b|/|$)", cmd))):
                    return False, f"PROTECTED_READ_PATH_DENIED: {prot!r} matched in Bash command", None

    if tool_name in WRITE_TOOLS:
        target_path = _extract_target_path(tool_input)
        if _path_matches(target_path, protected_patterns(cfg)):
            return False, f"PROTECTED_PATH_DENIED: {target_path}", None

    watch_note = None
    if hs.get("block_off_watch_writes", True):
        watch_err, watch_note = off_watch_write_check(
            tool_name, tool_input, cfg, str(payload.get("cwd") or "") or None, is_agy_payload(payload))
        if watch_err:
            return False, watch_err, None

    if tool_name in READ_TOOLS:
        target_path = _extract_target_path(tool_input)
        if _path_matches(target_path, hs.get("protected_read_paths", [])):
            return False, f"PROTECTED_READ_PATH_DENIED: {target_path}", None

    for rule in hs.get("banned_mcp_args", []):
        if ":" in rule:
            t_sub, bad_arg = rule.split(":", 1)
            if t_sub in tool_name and bad_arg in tool_input:
                return False, f"BANNED_MCP_ARG: {tool_name} forbids {bad_arg}", None

    if _DTG_MOD is not None:
        _DTG_MOD.record_date_reading(tool_name, tool_input, session_id)
        future_err = _DTG_MOD.check_future_dtg_deny(tool_name, tool_input)
        if future_err:
            return False, future_err, None
        if hs.get("trace_header_dtg", True):
            trace_err = _DTG_MOD.check_header_dtg_trace(
                tool_name, tool_input, session_id, transcript_path, payload.get("cwd")
            )
            if trace_err:
                return False, trace_err, None

    # Last deny, so a retry after reading INDEX_method meets no second surprise.
    if index_gate_on:
        gate_err = index_read_gate(tool_name, tool_input, session_id, transcript_path, _index_file(cfg),
                                   agy=is_agy_payload(payload))
        if gate_err:
            return False, gate_err, None

    if _DTG_MOD is not None:
        advisory = _DTG_MOD.check_header_dtg_warn(tool_name, tool_input)
        if advisory:
            return True, "HARD_STOPS_OK", f"{watch_note} {advisory}" if watch_note else advisory

    return True, "HARD_STOPS_OK", watch_note


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="PreToolUse hard-stop validator.")
    parser.add_argument("--payload-json", help="Optional JSON payload string (otherwise reads stdin if available).")
    args = parser.parse_args(argv)

    _, cfg, _ = load_config()
    raw = args.payload_json
    if raw is None and not sys.stdin.isatty():
        raw = sys.stdin.read().strip()

    if not raw:
        print("HARD_STOPS_OK (no payload)")
        return 0

    try:
        payload = json.loads(raw)
    except json.JSONDecodeError:
        print("HARD_STOPS_OK (non-json payload)")
        return 0

    if not isinstance(payload, dict):
        print("HARD_STOPS_OK (non-object payload)")
        return 0

    ok, msg, advisory = check_payload(payload, cfg)
    ask = consent_check(payload, cfg) if ok else None
    if ask and os.environ.get("TWOMOD1_HEADLESS", "").strip() == "1":
        ok, msg, ask = False, "CONSENT_DENIED_HEADLESS: " + ask.split(": ", 1)[1] + " Nobody can answer the ask here.", None
    if ask:
        if is_agy_payload(payload):
            print(json.dumps({"decision": "force_ask", "reason": ask}))
            return 0
        out = {"hookEventName": "PreToolUse", "permissionDecision": "ask", "permissionDecisionReason": ask}
        if advisory:
            out["additionalContext"] = advisory
        print(json.dumps({"hookSpecificOutput": out}))
        return 0
    if is_agy_payload(payload):
        # Antigravity: only a printed decision counts; exit codes and malformed output fail open.
        # "ask" is the neutral pass (it keeps the allow-list); "allow" would auto-approve, so never emit it.
        out = {"decision": "deny", "reason": msg} if not ok else {"decision": "ask"}
        if ok and advisory:
            out["reason"] = advisory
        print(json.dumps(out))
        return 0
    if not ok:
        print(json.dumps({"decision": "block", "reason": msg}))
        return 2
    if advisory:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "additionalContext": advisory}}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
