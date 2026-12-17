#!/usr/bin/env python3
# DTG: 202612171555 | STATUS: CURRENT
from __future__ import annotations

import argparse
import json
import os
import re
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
NAMED_FILE_REFUSED_RC = 3
NAMED_FILE_MAX_BYTES = 200_000
CREDENTIAL_DIR_NAMES = {".ssh", ".gnupg", ".aws", ".password-store", "keychains", "secrets"}
CREDENTIAL_FILE_NAMES = {".env", ".netrc", ".pgpass", ".npmrc", ".pypirc"}
KEY_MATERIAL_SUFFIXES = (".pem", ".key", ".p12", ".pfx", ".kdbx", ".keychain", ".keychain-db")
SECRET_STEM_RE = re.compile(r"(^|[_.\-])(secrets?|credentials?|passwords?|passwd|apikey|api_key|tokens?)$", re.I)
SSH_KEY_NAME_RE = re.compile(r"^id_(rsa|dsa|ecdsa|ed25519)", re.I)
PATH_MENTION_RE = re.compile(
    r"(?<![\w/.~-])(~?/?(?:[\w.-]+/)*\.?[\w-]+(?:\.[\w-]+)*\.[A-Za-z][A-Za-z0-9]{0,7}|~?/?(?:[\w.-]+/)*\.[A-Za-z][\w-]*)(?::\d+(?:-\d+)?)?"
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


def inline_named_files(text: str, root: Path, roots: tuple[Path, ...]) -> tuple[list[tuple[str, str]], list[tuple[str, str]], list[tuple[str, str]]]:
    """Return (inlined [(name, body)], not_inlined [(name, reason)], refused [(name, reason)])."""
    inlined: list[tuple[str, str]] = []
    skipped: list[tuple[str, str]] = []
    refused: list[tuple[str, str]] = []
    for tok in extract_path_mentions(text):
        p = Path(tok).expanduser()
        p = p if p.is_absolute() else root / p
        try:
            resolved = p.resolve()
        except OSError:
            continue
        if not resolved.is_file():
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
    return inlined, skipped, refused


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
    args = parser.parse_args(argv)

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
    inlined, skipped, refused = inline_named_files(body, root, roots)
    if refused:
        for name, why in refused:
            print(f"NAMED_FILE_REFUSED: {name} ({why})", file=sys.stderr)
        print("Remove or reword those mentions; no model called.", file=sys.stderr)
        return NAMED_FILE_REFUSED_RC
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
        model = args.model or agents.get("exec_a_peer_review_model", "gemini-4-hydrogen-high")
    cmd = peer_command(target, model, prompt)

    if args.dry_run:
        print("DRY_RUN:", " ".join(cmd[:-1]), "<prompt>")
        print(f"NAMED_FILES: inlined={[n for n, _ in inlined]} not_inlined={[n for n, _ in skipped]}")
        return 0

    proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True, env=peer_env())
    if proc.returncode != 0 or not proc.stdout.strip():
        print(f"PEER_REVIEW_FAIL: rc={proc.returncode} stderr={proc.stderr.strip()}", file=sys.stderr)
        return 1

    ok, errs = validate_review_body(proc.stdout)
    if not ok:
        for e in errs:
            print(f"ANTI_SYCOPHANCY_FAIL: {e}", file=sys.stderr)
        return 1

    reviews_dir = resolve_path(root, cfg, "reviews_dir")
    reviews_dir.mkdir(parents=True, exist_ok=True)
    out_file = reviews_dir / f"{now_dtg()}_peer_review_{args.topic}.md"
    out_file.write_text(proc.stdout, encoding="utf-8")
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
