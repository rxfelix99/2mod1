#!/usr/bin/env python3
# DTG: 202701010145 | STATUS: CURRENT
from __future__ import annotations

import argparse
import json
import math
import os
import re
import signal
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402
from lib.dtg import now_dtg  # noqa: E402

# --- Named-file inlining -------------------------------------------------------------------------
# The peer runs with no tools, so a path in the artifact is a reference it cannot open. Every file the
# artifact names that resolves inside the workspace (or memory_dir) is pasted into the packet, fenced.
# A named file that looks like a credential refuses the whole review before any model is called.
# A named path that is clearly a file (see is_clear_path_miss) but does not exist refuses the run too,
# so a review is never written about a file the peer was told about and could not read.
NAMED_FILE_REFUSED_RC = 3
NAMED_FILE_MISSING_RC = 5
REVIEWER_TIMEOUT_RC = 6
NAMED_FILE_MAX_BYTES = 200_000
KNOWN_ARTIFACT_EXTS = {"md", "py", "sh", "toml", "json", "csv", "txt", "yaml", "yml", "ini", "cfg", "html", "tex", "log"}
CREDENTIAL_DIR_NAMES = {".ssh", ".gnupg", ".aws", ".password-store", "keychains", "secrets"}
CREDENTIAL_FILE_NAMES = {".env", ".netrc", ".pgpass", ".npmrc", ".pypirc"}
KEY_MATERIAL_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".kdbx", ".keychain", ".keychain-db")
SECRET_STEM_RE = re.compile(r"(^|[_.\-])(secrets?|credentials?|passwords?|passwd|apikey|api_key|tokens?)$", re.I)
SSH_KEY_NAME_RE = re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)", re.I)
PATH_MENTION_RE = re.compile(
    r"(?<![\w/.~-])(~?/?(?:[\w.-]+/)*\.?[\w-]+(?:\.[\w-]+)*\.[A-Za-z][A-Za-z0-9]{0,7}|~?/?(?:[\w.-]+/)*\.[A-Za-z][\w-]*|~?/?(?:[\w.-]+/)+[\w-]+)(?::\d+(?:-\d+)?)?"
)


# --- Empty-artifact floor ------------------------------------------------------------------------
# A review of nothing still bills a model run: a failed `$(cat file)` or an empty `git show` expands to an
# empty artifact without any error. Under 200 B (UTF-8, surrounding whitespace stripped) is refused before
# any packet is built; a real plan, diff or design carries more than that.
ARTIFACT_MIN_BYTES = 200
ARTIFACT_TOO_SMALL_RC = 4

# --- Reviewer tool lockdown ----------------------------------------------------------------------
# Claude Code runs the peer with no tools at all (`--tools ""`). Antigravity has no such flag, and plan mode
# alone still lets its agent call MCP servers. A --settings deny rule for every permission namespace refuses
# shell, file reads and writes, URL access and every MCP call, including calls made by a subagent it spawns.
# Not covered (no permission action exists for them): web search and MCP resource listing/reading, both
# read-only. Re-check the deny list after an Antigravity upgrade.
AGY_DENY_SETTINGS = json.dumps({"permissions": {"deny": [
    "command(*)", "write_file(*)", "read_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)", "download_url(*)",
]}})


def peer_command(target: str, model: str, prompt: str) -> list[str]:
    """The headless reviewer call: flags first, the prompt last (agy needs `-p` last)."""
    if target == "claude":
        return ["claude", "-p", "--model", model, "--tools", "", "--permission-mode", "plan", prompt]
    return ["agy", "--mode", "plan", "--settings", AGY_DENY_SETTINGS, "--model", model, "-p", prompt]


def peer_env() -> dict[str, str]:
    """The reviewer's environment: TWOMOD1_HEADLESS=1, so guided mode adds no hint or explanation (spec §8, D7)."""
    env = dict(os.environ)
    env["TWOMOD1_HEADLESS"] = "1"
    return env


def sensitive_reason(path: Path) -> str | None:
    """Why a path must never be sent to a model, or None."""
    parts = [p.lower() for p in path.parts]
    for d in parts[:-1]:
        if d in CREDENTIAL_DIR_NAMES:
            return f"inside a credential directory ({d})"
    name = path.name.lower()
    if name in CREDENTIAL_FILE_NAMES or name.startswith(".env."):
        return f"credential file ({path.name})"
    if name.endswith(KEY_MATERIAL_SUFFIXES):
        return f"key material ({path.name})"
    if SSH_KEY_NAME_RE.match(name):
        return f"ssh key ({path.name})"
    stem = name.split(".", 1)[0] if not name.startswith(".") else name[1:].split(".", 1)[0]
    if SECRET_STEM_RE.search(stem):
        return f"secret-like name ({path.name})"
    return None


def extract_path_mentions(text: str) -> list[str]:
    """Path-like tokens in order of first mention (a bare word counts only with an extension or a leading dot)."""
    seen: list[str] = []
    for m in PATH_MENTION_RE.finditer(text):
        tok = m.group(1).rstrip(".")
        if tok and tok not in seen and not tok.startswith(("http", "www.")):
            seen.append(tok)
    return seen


def _inside(p: Path, roots: tuple[Path, ...]) -> bool:
    return any(p == r or r in p.parents for r in roots)


def is_clear_path_miss(tok: str, root: Path, roots: tuple[Path, ...]) -> bool:
    """True only when a token is clearly a file path that does not exist. All of these must hold:

    * it contains a `/` (a bare name such as `script.sh` or `console.log` is prose, never refused);
    * it is not a URL (`http`, `https`, `www.` prefix);
    * its last segment has a known artifact extension (an extensionless slash phrase such as `skills/packs`
      or `scripts/hooks` is prose, and so is a directory such as `docs/reference`);
    * it resolves inside a root (`root` for a relative token);
    * its parent directory exists (`scripts/nope.py` once `scripts/` exists; `nope_dir/x.md` does not qualify);
    * the file does not exist.
    """
    if "/" not in tok or "://" in tok or tok.startswith(("http", "www.")):
        return False
    name = tok.rstrip("/").rsplit("/", 1)[-1]
    stem, dot, ext = name.rpartition(".")
    if not (dot and stem and not name.startswith(".") and ext.lower() in KNOWN_ARTIFACT_EXTS):
        return False
    p = Path(tok).expanduser()
    p = p if p.is_absolute() else root / p
    try:
        resolved = p.resolve()
    except OSError:
        return False
    if resolved.exists() or not _inside(resolved, roots):
        return False
    return resolved.parent.is_dir()


def inline_named_files(text: str, root: Path, roots: tuple[Path, ...]) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """Return (inlined [(name, body)], not_inlined [(name, reason)], refused [(name, reason)],
    missing [(name, reason)]). A missing name is one inside a root that is clearly a file path."""
    inlined: list[tuple[str, str]] = []
    skipped: list[tuple[str, str]] = []
    refused: list[tuple[str, str]] = []
    missing: list[tuple[str, str]] = []
    for tok in extract_path_mentions(text):
        p = Path(tok).expanduser()
        p = p if p.is_absolute() else root / p
        try:
            resolved = p.resolve()
        except OSError:
            continue
        if not resolved.is_file():
            if is_clear_path_miss(tok, root, roots):
                missing.append((tok, "no such file"))
            elif not resolved.exists():
                skipped.append((tok, "no such file; not refused"))
            continue
        why = sensitive_reason(p) or sensitive_reason(resolved)
        if why:
            refused.append((tok, why))
            continue
        if not _inside(resolved, roots):
            skipped.append((tok, "outside the workspace and memory_dir"))
            continue
        size = resolved.stat().st_size
        if size > NAMED_FILE_MAX_BYTES:
            skipped.append((tok, f"{size} B over the {NAMED_FILE_MAX_BYTES} B cap"))
            continue
        try:
            inlined.append((tok, resolved.read_text(encoding="utf-8")))
        except UnicodeDecodeError:
            skipped.append((tok, "not UTF-8 text"))
    return inlined, skipped, refused, missing


# --- Reviewer time limit -------------------------------------------------------------------------
# A headless review over ~50 KB ran past the old fixed 360 s wait and was lost with no record. The limit now
# scales with the packet sent to the model: TIMEOUT_BASE_S + TIMEOUT_PER_KB_S for each KB of packet (a
# started KB counts), capped at TIMEOUT_MAX_S. `--timeout` overrides it.
TIMEOUT_BASE_S = 300
TIMEOUT_PER_KB_S = 12
TIMEOUT_MAX_S = 3600
KILL_GRACE_S = 5


def reviewer_timeout(packet_bytes: int) -> int:
    """Seconds allowed for a reviewer run on a packet of `packet_bytes`: base + per-KB, capped."""
    kb = -(-max(packet_bytes, 0) // 1024)  # ceiling division
    return min(TIMEOUT_MAX_S, TIMEOUT_BASE_S + TIMEOUT_PER_KB_S * kb)


def _kill_group(proc: subprocess.Popen) -> None:
    """Stop the reviewer and everything it started: SIGTERM to the process group, then SIGKILL after a grace."""
    def send(sig: int) -> None:
        try:
            os.killpg(proc.pid, sig)
        except OSError:
            pass

    send(signal.SIGTERM)
    try:
        proc.wait(timeout=KILL_GRACE_S)
    except subprocess.TimeoutExpired:
        pass
    send(signal.SIGKILL)


def run_reviewer(cmd: list[str], cwd: Path, timeout: float) -> tuple[int, str, str, bool]:
    """Run the reviewer in its own process group. Returns (rc, stdout, stderr, timed_out); on expiry the whole
    group is killed, so a child the reviewer spawned cannot outlive the run or hold its output pipes open. A
    descendant that leaves the group and keeps the pipes open is not waited for beyond KILL_GRACE_S."""
    proc = subprocess.Popen(cmd, cwd=str(cwd), stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True,
                            start_new_session=True, env=peer_env())
    try:
        out, err = proc.communicate(timeout=timeout)
        return proc.returncode, out, err, False
    except subprocess.TimeoutExpired:
        _kill_group(proc)
        try:
            out, err = proc.communicate(timeout=KILL_GRACE_S)
        except subprocess.TimeoutExpired:
            # A descendant that left the group (its own session) still holds the pipes: stop reading them.
            out, err = "", ""
            for pipe in (proc.stdout, proc.stderr):
                if pipe is not None:
                    pipe.close()
        rc = proc.returncode if proc.returncode is not None else -signal.SIGKILL
        return rc, out, err, True


def fence_for(body: str) -> str:
    longest = max((len(m) for m in re.findall(r"`{3,}", body)), default=0)
    return "`" * max(3, longest + 1)


def render_named_files(inlined: list[tuple[str, str]], skipped: list[tuple[str, str]]) -> str:
    if not inlined and not skipped:
        return ""
    out = ["", "---", "NAMED FILES (the artifact names these by path; their contents follow):"]
    for name, body in inlined:
        fence = fence_for(body)
        out += [f"### {name}", fence, body.rstrip("\n"), fence]
    for name, why in skipped:
        out.append(f"### {name} — NOT INLINED ({why}): treat any claim about its contents as NOT VERIFIED.")
    return "\n".join(out) + "\n"


def extract_section(text: str, heading: str) -> str:
    pattern = rf"^##[ \t]+{re.escape(heading)}[ \t]*$\n(.*?)(?=^##[ \t]+|\Z)"
    m = re.search(pattern, text, re.MULTILINE | re.DOTALL)
    return m.group(1).strip() if m else ""


def validate_review_body(text: str) -> tuple[bool, list[str]]:
    errors: list[str] = []
    for req in ("VERDICT", "VERIFIED", "NOT VERIFIED", "FINDINGS", "LAW COLLISIONS"):
        matches = re.findall(rf"^##[ \t]+{re.escape(req)}[ \t]*$", text, re.MULTILINE)
        if len(matches) > 1:
            errors.append(f"DUPLICATE_SECTION: ## {req} ({len(matches)}x)")
        sec = extract_section(text, req)
        if not sec:
            errors.append(f"EMPTY_OR_MISSING_SECTION: ## {req}")
    return len(errors) == 0, errors


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Dispatch or validate read-only Executive Peer Review.")
    parser.add_argument("artifact", help="Path to artifact to review.")
    parser.add_argument("--topic", required=True, help="Short slug for output filename.")
    parser.add_argument("--direction", choices=["auto", "a_to_b", "b_to_a"], default="auto")
    parser.add_argument("--model", help="Override target peer model.")
    parser.add_argument("--dry-run", action="store_true", help="Print command without invoking harness.")
    parser.add_argument("--parse-only", help="Validate an existing raw peer-review output file.")
    parser.add_argument(
        "--timeout", type=float, metavar="SECONDS",
        help=(f"Seconds the reviewer process may run before its process group is killed (exit {REVIEWER_TIMEOUT_RC}). "
              f"Default from the packet sent to the model: {TIMEOUT_BASE_S} s + {TIMEOUT_PER_KB_S} s per KB of packet "
              f"(a started KB counts), capped at {TIMEOUT_MAX_S} s."),
    )
    args = parser.parse_args(argv)
    if args.timeout is not None and (not math.isfinite(args.timeout) or args.timeout <= 0):
        parser.error("--timeout must be a finite, positive number of seconds")

    root, cfg, _ = load_config()
    if args.parse_only:
        raw = Path(args.parse_only).read_text(encoding="utf-8")
        ok, errs = validate_review_body(raw)
        if not ok:
            for e in errs:
                print(f"REVIEW_INVALID: {e}", file=sys.stderr)
            return 1
        print("REVIEW_VALID: anti-sycophancy sections populated.")
        return 0

    mode = cfg.get("workspace", {}).get("mode", "1mod")
    if mode != "2mod" and not args.dry_run:
        print("PEER_REVIEW_SKIPPED: requires 2mod mode (or pass --dry-run).", file=sys.stderr)
        return 2

    artifact_path = Path(args.artifact)
    if not artifact_path.is_file():
        print(f"ERROR: artifact not found: {artifact_path}", file=sys.stderr)
        return 1

    artifact_why = sensitive_reason(artifact_path) or sensitive_reason(artifact_path.resolve())
    if artifact_why:
        print(f"NAMED_FILE_REFUSED: artifact {artifact_path} is a {artifact_why}; no model called.", file=sys.stderr)
        return NAMED_FILE_REFUSED_RC

    contract = (root / "reviews" / "_peer_review_contract.md").read_text(encoding="utf-8")
    body = artifact_path.read_text(encoding="utf-8")
    roots = (root.resolve(), resolve_path(root, cfg, "memory_dir").resolve())
    inlined, skipped, refused, missing = inline_named_files(body, root, roots)
    if refused:
        for name, why in refused:
            print(f"NAMED_FILE_REFUSED: {name} ({why})", file=sys.stderr)
        print("Remove or reword those mentions; no model called.", file=sys.stderr)
        return NAMED_FILE_REFUSED_RC
    if missing:
        for name, why in missing:
            print(f"NAMED_FILE_MISSING: {name} ({why})", file=sys.stderr)
        print("Fix the path or reword the mention so it is not a file path; no model called.", file=sys.stderr)
        return NAMED_FILE_MISSING_RC
    size = len(body.strip().encode("utf-8"))
    if size < ARTIFACT_MIN_BYTES:
        print(f"ARTIFACT_TOO_SMALL: {artifact_path} holds {size} B (surrounding whitespace stripped), under the "
              f"{ARTIFACT_MIN_BYTES} B floor; no model called. Check that the file was written.", file=sys.stderr)
        return ARTIFACT_TOO_SMALL_RC
    prompt = (
        f"{contract}\n\nUse NO tools; reason from the text only.\n\n"
        f"---\nARTIFACT ({artifact_path.name}):\n{body}\n"
        f"{render_named_files(inlined, skipped)}"
    )

    agents = cfg.get("agents", {})
    target = "claude" if args.direction == "a_to_b" else "agy"
    if args.direction == "auto":
        w = subprocess.run([sys.executable, str(root / "scripts" / "watch.py"), "--status"], capture_output=True, text=True)
        a_name = agents.get("exec_a_name", "Solon")
        target = "claude" if f"on_watch={a_name}" in w.stdout else "agy"

    if target == "claude":
        model = args.model or agents.get("exec_b_default_model", "opus")
    else:
        model = args.model or agents.get("exec_a_peer_review_model", "gemini-helium-high")
    cmd = peer_command(target, model, prompt)

    if args.dry_run:
        print("DRY_RUN:", " ".join(cmd[:-1]), "<prompt>")
        print(f"NAMED_FILES: inlined={[n for n, _ in inlined]} not_inlined={[n for n, _ in skipped]}")
        return 0

    limit = args.timeout if args.timeout is not None else reviewer_timeout(len(prompt.encode("utf-8")))
    rc, out, err, timed_out = run_reviewer(cmd, root, limit)
    if timed_out:
        print(f"PEER_REVIEW_TIMEOUT: the reviewer ran past {limit:g} s; its process group was killed and no review "
              f"was written. Raise --timeout (default: {TIMEOUT_BASE_S} s + {TIMEOUT_PER_KB_S} s per KB of packet).",
              file=sys.stderr)
        return REVIEWER_TIMEOUT_RC
    if rc != 0 or not out.strip():
        print(f"PEER_REVIEW_FAIL: rc={rc} stderr={err.strip()}", file=sys.stderr)
        return 1

    ok, errs = validate_review_body(out)
    if not ok:
        for e in errs:
            print(f"ANTI_SYCOPHANCY_FAIL: {e}", file=sys.stderr)
        return 1

    reviews_dir = resolve_path(root, cfg, "reviews_dir")
    reviews_dir.mkdir(parents=True, exist_ok=True)
    out_file = reviews_dir / f"{now_dtg()}_peer_review_{args.topic}.md"
    out_file.write_text(out, encoding="utf-8")
    print(f"PEER_REVIEW_OK: {out_file}")
    return 0


def _main_with_offer() -> int:
    rc = main()
    if rc == 0:
        try:
            from lib.guidance import offer_after_script
            offer_after_script("peer-review")  # guided, terminal only, stderr only (spec §4)
        except Exception:
            pass
    return rc


if __name__ == "__main__":
    raise SystemExit(_main_with_offer())
