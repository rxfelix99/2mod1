#!/usr/bin/env python3
# DTG: 202612171556 | STATUS: CURRENT
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402

LEDGER_LINE_RE = re.compile(r"✗\s*\d+×`?\s*·\s*`?✓\s*\d+×")
SYSTEM_REMINDER_RE = re.compile(r"<system-reminder>.*?</system-reminder>", re.DOTALL)
USER_REQUEST_RE = re.compile(r"<USER_REQUEST>(.*?)</USER_REQUEST>", re.DOTALL)
NOISE_PREFIXES = (
    "<system-reminder",
    "<task-notification",
    "<command-name",
    "<local-command",
    "<ide_selection>",
    "[Request interrupted by user]",
)


def check_personality_cap(root: Path, cfg: dict, agent: str) -> tuple[bool, str]:
    pdir = resolve_path(root, cfg, "personality_dir")
    slot = "exec_a.md" if agent == "exec_a" else "exec_b.md"
    target = pdir / slot
    max_bytes = int(cfg.get("caps", {}).get("personality_max_bytes", 8000))
    if not target.is_file():
        return False, f"MISSING_PERSONALITY: {target}"
    raw = target.read_bytes()
    if len(raw) > max_bytes:
        return False, f"CAP_EXCEEDED: {slot} {len(raw)} B > {max_bytes} B"
    text = raw.decode("utf-8", errors="replace")
    if not LEDGER_LINE_RE.search(text):
        return False, f"LEDGER_SYNTAX_MISSING: {slot} has no '✗ N× · ✓ M×' counter"
    return True, f"CAP_OK: {slot} {len(raw)}/{max_bytes} B"


def _extract_claude_text(content: object) -> str:
    if isinstance(content, str):
        cleaned = SYSTEM_REMINDER_RE.sub("", content).strip()
        if any(cleaned.startswith(p) for p in NOISE_PREFIXES):
            return ""
        return cleaned
    if isinstance(content, list):
        parts: list[str] = []
        for block in content:
            if isinstance(block, dict) and block.get("type") == "text":
                txt = SYSTEM_REMINDER_RE.sub("", str(block.get("text", ""))).strip()
                if txt and not any(txt.startswith(p) for p in NOISE_PREFIXES):
                    parts.append(txt)
        return "\n".join(parts).strip()
    return ""


def parse_transcript_file(
    path: Path,
    workspace_root: Path,
    listed_in_config: bool,
    confirm_workspace: str | None,
    allow_any_cwd: bool,
) -> list[dict]:
    if not path.is_file():
        raise FileNotFoundError(f"FAIL_CLOSED: transcript not found: {path}")

    turns: list[dict] = []
    detected_schema: str | None = None

    for raw_line in path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line:
            continue
        try:
            obj = json.loads(line)
        except json.JSONDecodeError as exc:
            raise ValueError(f"SCHEMA_MISMATCH: invalid JSON in {path}: {exc}") from exc

        if "type" in obj and obj["type"] in {
            "user",
            "assistant",
            "api-request-blob",
            "api-request",
            "api-request-shape",
            "attachment",
            "queue-operation",
            "file-history-snapshot",
            "last-prompt",
            "ai-title",
            "cost-state",
            "atis-latch",
            "api-request-route",
            "data-flow-records",
            "tools-used",
        }:
            detected_schema = "claude"
            rtype = obj["type"]
            if rtype not in {"user", "assistant"}:
                continue
            if obj.get("isSidechain"):
                continue
            cwd = obj.get("cwd")
            if not allow_any_cwd and cwd and Path(cwd).resolve() != workspace_root.resolve():
                continue
            if rtype == "user":
                if obj.get("isMeta") or obj.get("sourceToolUseID") or obj.get("toolUseResult"):
                    continue
                if obj.get("promptSource") in {"hook", "system", "task-notification"}:
                    continue
                if obj.get("turnOrigin") in {"hook", "system", "task-notification"}:
                    continue
                msg = obj.get("message", {})
                text = _extract_claude_text(msg.get("content", ""))
                if text:
                    turns.append({"role": "user", "text": text})
            else:
                msg = obj.get("message", {})
                text = _extract_claude_text(msg.get("content", ""))
                if text:
                    turns.append({"role": "assistant", "text": text})
        elif "step_index" in obj and "source" in obj and "type" in obj:
            detected_schema = "agy"
            if not listed_in_config and confirm_workspace != workspace_root.name:
                raise PermissionError(
                    "FAIL_CLOSED: Antigravity JSONL lacks workspace field; "
                    "list path in [personality] transcript_paths or pass --confirm-workspace"
                )
            src = obj.get("source")
            rtype = obj.get("type")
            if src == "USER_EXPLICIT" and rtype == "USER_INPUT":
                content = str(obj.get("content", ""))
                m = USER_REQUEST_RE.search(content)
                text = m.group(1).strip() if m else content.strip()
                if text:
                    turns.append({"role": "user", "text": text})
            elif src == "MODEL" and rtype == "PLANNER_RESPONSE":
                text = str(obj.get("content", "")).strip()
                if text:
                    turns.append({"role": "assistant", "text": text})
        else:
            raise ValueError(f"SCHEMA_MISMATCH: unrecognized transcript record keys in {path}")

    if detected_schema is None or not turns:
        raise ValueError(f"SCHEMA_MISMATCH: zero valid turns extracted from {path}")
    return turns


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Fail-closed P1-P7 personality extractor & cap validator.")
    parser.add_argument("--agent", choices=["exec_a", "exec_b"], required=True)
    parser.add_argument("--transcript", action="append", default=[], help="Explicit transcript JSONL path.")
    parser.add_argument("--confirm-workspace", help="Workspace name confirmation for Antigravity JSONL.")
    parser.add_argument("--allow-any-cwd", action="store_true")
    parser.add_argument("--check-cap", action="store_true")
    parser.add_argument("--verify-load-prompt", action="store_true")
    parser.add_argument("--json", action="store_true")
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    if args.check_cap:
        ok, msg = check_personality_cap(root, cfg, args.agent)
        print(msg)
        return 0 if ok else 1

    if args.verify_load_prompt:
        mode = cfg.get("workspace", {}).get("mode", "1mod")
        default_harness = cfg.get("workspace", {}).get("default_harness", "claude")
        if mode == "1mod" and default_harness == "claude":
            print('claude -p --model sonnet --tools "" --permission-mode plan "Report loaded SENTINEL tokens only."')
        elif mode == "1mod" and default_harness == "agy":
            print('agy --mode plan --model gemini-4-hydrogen-low -p "Use NO tools. Report loaded SENTINEL tokens only."')
        else:
            print('claude -p --model sonnet --tools "" --permission-mode plan "Report loaded SENTINEL tokens only."')
            print('agy --mode plan --model gemini-4-hydrogen-low -p "Use NO tools. Report loaded SENTINEL tokens only."')
        return 0

    configured_paths = [str(p) for p in cfg.get("personality", {}).get("transcript_paths", [])]
    requested = args.transcript or configured_paths
    if not requested:
        print("FAIL_CLOSED: no --transcript paths provided and [personality] transcript_paths is empty.", file=sys.stderr)
        return 2

    all_turns: list[dict] = []
    for raw_p in requested:
        p = Path(raw_p)
        if not p.is_absolute():
            p = root / p
        listed = raw_p in configured_paths or str(p) in configured_paths
        try:
            extracted = parse_transcript_file(
                p,
                workspace_root=root,
                listed_in_config=listed,
                confirm_workspace=args.confirm_workspace,
                allow_any_cwd=args.allow_any_cwd,
            )
        except (FileNotFoundError, PermissionError) as exc:
            print(str(exc), file=sys.stderr)
            return 2
        except ValueError as exc:
            print(str(exc), file=sys.stderr)
            return 3
        all_turns.extend(extracted)

    summary = {
        "agent": args.agent,
        "sessions": len(requested),
        "human_turns": sum(1 for t in all_turns if t["role"] == "user"),
        "assistant_turns": sum(1 for t in all_turns if t["role"] == "assistant"),
        "turns": all_turns,
    }
    if args.json:
        print(json.dumps(summary, indent=2))
    else:
        print(
            f"P1_OK: agent={args.agent} sessions={summary['sessions']} "
            f"human_turns={summary['human_turns']} assistant_turns={summary['assistant_turns']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
