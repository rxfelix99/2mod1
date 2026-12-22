#!/usr/bin/env python3
# DTG: 202612221424 | STATUS: CURRENT
from __future__ import annotations

import argparse
import importlib.util
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402
from lib.dtg import now_dtg  # noqa: E402

DTG_LINE_RE = re.compile(r"\A<!--\s*DTG:\s*\d{12}\s*-->")
H1_RE = re.compile(r"^# .*$", re.MULTILINE)
STATUS_LINE_RE = re.compile(r"^\*\*Status:\*\*.*$", re.MULTILINE)


FENCE_RE = re.compile(r"^[ \t]{0,3}(`{3,}|~{3,})")
RUN_BY_RE = re.compile(r"^\s*(?:[-*]\s+)?\*\*Run by:\*\*[ \t]*(.*?)[ \t]*$", re.MULTILINE)


def _log_entries(log_text: str) -> list[tuple[str, list[str]]]:
    """Level-2 entries of a log as (heading, body lines). A `## ` line inside a fenced block is output, not a heading."""
    entries: list[tuple[str, list[str]]] = []
    fence: str | None = None
    for line in log_text.split("\n"):
        m = FENCE_RE.match(line)
        if fence is None and line.startswith("## "):
            entries.append((line, []))
            continue
        if m:
            mark = m.group(1)
            if fence is None:
                fence = mark
            elif mark[0] == fence[0] and len(mark) >= len(fence) and not line.strip()[len(mark):].strip():
                fence = None
        if entries:
            entries[-1][1].append(line)
    return entries


def _fenced_output(body: list[str]) -> bool:
    """True when the body holds a closed fenced block with at least one non-blank line inside."""
    fence: str | None = None
    inner: list[str] = []
    for line in body:
        m = FENCE_RE.match(line)
        if fence is None:
            if m:
                fence, inner = m.group(1), []
            continue
        if m and m.group(1)[0] == fence[0] and len(m.group(1)) >= len(fence) and not line.strip()[len(m.group(1)):].strip():
            if any(x.strip() for x in inner):
                return True
            fence = None
            continue
        inner.append(line)
    return False


def step_evidence_errors(log_text: str, sn: str, log_name: str) -> list[str]:
    """A closed step's log entry needs a `## ... SN` heading, a **Run by:** line naming who ran it, and a
    non-empty fenced block of the step's output (workflow_law.md §IV-A-2). Any one matching entry may carry them."""
    head_re = re.compile(rf"^##[ \t]+.*\b{re.escape(sn)}(?!\.\d)\b")
    entries = [body for head, body in _log_entries(log_text) if head_re.match(head)]
    if not entries:
        return [f"LOG_MISSING_STEP: {sn} lacks a level-2 heading in {log_name}"]

    def has_run_by(body: list[str]) -> bool:
        for m in RUN_BY_RE.finditer("\n".join(body)):
            who = m.group(1).strip()
            if who and not (who.startswith("<") and who.endswith(">")):
                return True
        return False

    errors: list[str] = []
    if not any(has_run_by(b) for b in entries):
        errors.append(f"LOG_RUN_BY_MISSING: {sn} entry in {log_name} lacks a `**Run by:** <who ran it>` line")
    if not any(_fenced_output(b) for b in entries):
        errors.append(f"LOG_EVIDENCE_MISSING: {sn} entry in {log_name} lacks a non-empty fenced block of the step's output")
    return errors


def _load_audit_module():
    path = Path(__file__).resolve().parent / "audit-project.py"
    spec = importlib.util.spec_from_file_location("audit_project_close", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _bump_dtg(text: str, dtg: str) -> str:
    if DTG_LINE_RE.match(text):
        return DTG_LINE_RE.sub(f"<!-- DTG: {dtg} -->", text, count=1)
    return f"<!-- DTG: {dtg} -->\n{text}"


def _after_h1(text: str, line: str) -> str:
    m = H1_RE.search(text)
    if not m:
        return text.rstrip("\n") + f"\n\n{line}\n"
    return text[: m.end()] + f"\n\n{line}" + text[m.end():]


def archive_project(root: Path, cfg: dict, slug: str, rule11: str, dtg: str) -> int:
    """Canonical Archiving Sequence (projects_law.md §IV-A.7) in one defined format, written only after every
    precondition holds, then verified by audit-project.py. Rule 11 itself is the agent's work: --rule11 records
    where the durable facts landed."""
    audit = _load_audit_module()
    proj_dir = resolve_path(root, cfg, "projects_dir") / slug
    pre = audit.audit_one_project(root, cfg, slug)
    if pre.get("archived"):
        if pre["verdict"] == "ARCHIVED":
            print(f"ARCHIVE_OK: {slug} already archived; nothing written.")
            return 0
        print(f"ARCHIVE_REFUSED: {slug} is partly archived; fix these by hand:", file=sys.stderr)
        for f in pre["findings"]:
            print(f"  - {f}", file=sys.stderr)
        return 1
    refusals = list(pre["findings"])
    open_steps = [sn for sn, info in pre.get("plan_steps", {}).items() if not info["done"]]
    if open_steps:
        refusals.append(f"OPEN_STEPS: {', '.join(open_steps)} not ✅ in plan (close each with --step first)")
    log_p = proj_dir / f"{slug}_log.md"
    log_text = log_p.read_text(encoding="utf-8") if log_p.is_file() else ""
    unlogged = [sn for sn in pre.get("plan_steps", {})
                if not re.search(rf"^##[ \t]+.*\b{re.escape(sn)}(?!\.\d)\b", log_text, re.MULTILINE)]
    if unlogged:
        refusals.append(f"LOG_MISSING_STEP: {', '.join(unlogged)} lack a level-2 heading in {log_p.name}")
    if pre.get("sbs_steps"):
        refusals.append(f"SBS_NOT_EMPTY: {', '.join(s['sn'] for s in pre['sbs_steps'])} still in SBS")
    files = {
        "readme": proj_dir / f"_README_{slug}.md",
        "plan": proj_dir / f"{slug}_plan.md",
        "sbs": proj_dir / f"{slug}_sbs.md",
        "log": proj_dir / f"{slug}_log.md",
    }
    texts = {k: p.read_text(encoding="utf-8") for k, p in files.items() if p.is_file()}
    readme = texts.get("readme", "")
    if audit.lifecycle_of(readme) is None:
        refusals.append("LIFECYCLE_ROW_MISSING: README Properties table has no `| lifecycle | ... |` row")
    if refusals:
        for r in refusals:
            print(f"ARCHIVE_REFUSED: {r}", file=sys.stderr)
        return 1

    day = f"{dtg[0:4]}-{dtg[4:6]}-{dtg[6:8]}"
    status = f"::archive — archived {day}."
    readme = audit.LIFECYCLE_ROW_RE.sub("| lifecycle | ::archive |", readme, count=1)
    if audit.STATUS_ROW_RE.search(readme):
        readme = audit.STATUS_ROW_RE.sub(f"| status | {status} |", readme, count=1)
    readme = _after_h1(readme, f"> **ARCHIVED {day}**")
    new = {"readme": readme}
    for k in ("plan", "sbs"):
        t = texts[k]
        line = f"**Status:** {status}"
        new[k] = STATUS_LINE_RE.sub(line, t, count=1) if STATUS_LINE_RE.search(t) else _after_h1(t, line)
    steps = ", ".join(pre.get("plan_steps", {}).keys())
    new["log"] = texts["log"].rstrip("\n") + (
        f"\n\n## {dtg} — Project Archived\n- Steps closed: {steps}.\n- Rule 11: {rule11.strip()}\n"
    )
    for k, p in files.items():
        p.write_text(_bump_dtg(new[k], dtg), encoding="utf-8")

    post = audit.audit_one_project(root, cfg, slug)
    if post["verdict"] != "ARCHIVED":
        print(f"ARCHIVE_FAIL: {slug} verdict {post['verdict']} after writing:", file=sys.stderr)
        for f in post["findings"]:
            print(f"  - {f}", file=sys.stderr)
        return 1
    print(f"ARCHIVE_OK: {slug} archived {day}: README banner and lifecycle, plan and SBS status, log entry; audit verdict ARCHIVED.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify step closure for a 2mod1 project.")
    parser.add_argument("slug", help="Project slug.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--step", help="Step identifier (e.g. S0).")
    mode.add_argument("--archive", action="store_true", help="Archive the project once every step is closed.")
    parser.add_argument("--rule11", help="With --archive: where the durable facts landed (Rule 11).")
    parser.add_argument("--now", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.archive and not (args.rule11 or "").strip():
        parser.error("--archive needs --rule11 naming where the durable facts landed")
    if args.rule11 and not args.archive:
        parser.error("--rule11 is used only with --archive")
    dtg = args.now or now_dtg()
    if not re.fullmatch(r"\d{12}", dtg):
        parser.error("--now takes YYYYMMDDTTTT")

    root, cfg, _ = load_config()
    slug = args.slug.lstrip("#")
    if cfg.get("stores", {}).get("project_store") == "custom":
        cmd = cfg.get("stores", {}).get("close_project_cmd", "").strip()
        if cmd:
            tail = ["--archive", "--rule11", args.rule11] if args.archive else ["--step", args.step]
            return subprocess.run([cmd, slug, *tail], cwd=str(root)).returncode

    if args.archive:
        return archive_project(root, cfg, slug, args.rule11, dtg)

    proj_dir = resolve_path(root, cfg, "projects_dir") / slug
    plan_p = proj_dir / f"{slug}_plan.md"
    sbs_p = proj_dir / f"{slug}_sbs.md"
    log_p = proj_dir / f"{slug}_log.md"
    errors: list[str] = []

    if not proj_dir.is_dir():
        print(f"ERROR: missing project dir {proj_dir}", file=sys.stderr)
        return 1

    sn = args.step.strip()
    sn_re = re.escape(sn)
    if not log_p.is_file():
        errors.append(f"LOG_MISSING_STEP: {sn} lacks a level-2 heading in {log_p.name}")
    else:
        errors.extend(step_evidence_errors(log_p.read_text(encoding="utf-8"), sn, log_p.name))

    if not plan_p.is_file():
        errors.append(f"MISSING_PLAN: {plan_p.name}")
    else:
        plan_text = plan_p.read_text(encoding="utf-8")
        if not re.search(rf"^- {sn_re}(?!\.\d)[.:][ \t]+✅", plan_text, re.MULTILINE):
            errors.append(f"PLAN_NOT_MARKED_DONE: {sn} lacks ✅ in {plan_p.name}")

    if not sbs_p.is_file():
        errors.append(f"MISSING_SBS: {sbs_p.name}")
    else:
        sbs_text = sbs_p.read_text(encoding="utf-8")
        if re.search(rf"^##[ \t]+{sn_re}(?!\.\d)(?:[ \t]+—|$)", sbs_text, re.MULTILINE):
            errors.append(f"SBS_STILL_CONTAINS_STEP: remove {sn} from {sbs_p.name}")

    if errors:
        for e in errors:
            print(f"CLOSE_FAIL: {e}", file=sys.stderr)
        return 1

    print(f"CLOSE_OK: {slug} {sn} logged with Run by and output evidence, marked ✅ in plan, and removed from SBS.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
