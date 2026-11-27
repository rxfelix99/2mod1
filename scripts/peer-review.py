#!/usr/bin/env python3
# DTG: 202611271544 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402
from lib.dtg import now_dtg  # noqa: E402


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

    contract = (root / "reviews" / "_peer_review_contract.md").read_text(encoding="utf-8")
    body = artifact_path.read_text(encoding="utf-8")
    prompt = (
        f"{contract}\n\nUse NO tools; reason from the text only.\n\n"
        f"---\nARTIFACT ({artifact_path.name}):\n{body}\n"
    )

    agents = cfg.get("agents", {})
    target = "claude" if args.direction == "a_to_b" else "agy"
    if args.direction == "auto":
        w = subprocess.run([sys.executable, str(root / "scripts" / "watch.py"), "--status"], capture_output=True, text=True)
        a_name = agents.get("exec_a_name", "Solon")
        target = "claude" if f"on_watch={a_name}" in w.stdout else "agy"

    if target == "claude":
        model = args.model or agents.get("exec_b_default_model", "opus")
        cmd = ["claude", "-p", "--model", model, "--tools", "", "--permission-mode", "plan", prompt]
    else:
        model = args.model or agents.get("exec_a_peer_review_model", "gemini-4-hydrogen-high")
        cmd = ["agy", "--mode", "plan", "--model", model, "-p", prompt]

    if args.dry_run:
        print("DRY_RUN:", " ".join(cmd[:-1]), "<prompt>")
        return 0

    proc = subprocess.run(cmd, cwd=str(root), capture_output=True, text=True)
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


if __name__ == "__main__":
    raise SystemExit(main())
