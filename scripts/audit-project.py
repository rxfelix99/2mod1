#!/usr/bin/env python3
# DTG: 202612221417 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402
from lib.dtg import validate_dtg_file  # noqa: E402

PLAN_STEP_RE = re.compile(r"^- (S\d+(?:\.\d+)?)[.:]\s+(✅\s+)?(.+?)(?:\s+—\s+\*\*Run on:\*\*\s*(.+))?$")
BOLD_PLAN_STEP_RE = re.compile(r"^- \*\*S\d+(?:\.\d+)?[.:]?\*\*")
STEP_BULLET_RE = re.compile(r"^- (?:✅\s*)?(S\d+(?:\.\d+)?)")
AMBIGUOUS_STEP_RE = re.compile(r"\bStep\s+\d+\b")
SBS_STEP_RE = re.compile(r"^##\s+(S\d+(?:\.\d+)?)\s+—\s+(.+)$")
WIKILINK_RE = re.compile(r"\[\[([^\]]+)\]\]")
LIFECYCLE_ROW_RE = re.compile(r"^\|\s*lifecycle\s*\|\s*(\S+)\s*\|", re.MULTILINE)
STATUS_ROW_RE = re.compile(r"^\|\s*status\s*\|.*\|[ \t]*$", re.MULTILINE)
# The archive format close-project.py --archive writes and this audit checks (projects_law.md §IV-A.7).
ARCHIVE_BANNER_RE = re.compile(r"^> \*\*ARCHIVED (\d{4}-\d{2}-\d{2})\*\*", re.MULTILINE)
ARCHIVE_STATUS_RE = re.compile(r"^\*\*Status:\*\* ::archive — archived \d{4}-\d{2}-\d{2}\.$", re.MULTILINE)
ARCHIVE_LOG_RE = re.compile(r"^## \d{12} — Project Archived$", re.MULTILINE)


def lifecycle_of(readme_text: str) -> str | None:
    m = LIFECYCLE_ROW_RE.search(readme_text)
    return m.group(1) if m else None


def _archive_findings(core_files: dict, plan_steps: dict, sbs_steps: list) -> tuple[bool, list[str]]:
    """(archived, findings). A project counts as archived when its README lifecycle is ::archive or it carries
    the ARCHIVED banner; the findings name every part of the archive format that is missing or contradicted."""
    def read(label: str) -> str:
        p = core_files[label]
        return p.read_text(encoding="utf-8") if p.is_file() else ""

    readme = read("readme")
    tagged = lifecycle_of(readme) == "::archive"
    banner = bool(ARCHIVE_BANNER_RE.search(readme))
    if not (tagged or banner):
        return False, []
    findings: list[str] = []
    if not tagged:
        findings.append("ARCHIVE_LIFECYCLE_MISMATCH: README carries the ARCHIVED banner but lifecycle is not ::archive")
    if not banner:
        findings.append("ARCHIVE_BANNER_MISSING: README lacks `> **ARCHIVED YYYY-MM-DD**` under its title")
    for label in ("plan", "sbs"):
        if not ARCHIVE_STATUS_RE.search(read(label)):
            findings.append(f"ARCHIVE_STATUS_MISSING: {core_files[label].name} lacks `**Status:** ::archive — archived YYYY-MM-DD.`")
    if not ARCHIVE_LOG_RE.search(read("log")):
        findings.append(f"ARCHIVE_LOG_MISSING: {core_files['log'].name} lacks a `## YYYYMMDDTTTT — Project Archived` entry")
    open_steps = [sn for sn, info in plan_steps.items() if not info["done"]]
    if open_steps:
        findings.append(f"ARCHIVED_WITH_OPEN_STEPS: {', '.join(open_steps)} not ✅ in plan")
    if sbs_steps:
        findings.append(f"ARCHIVED_SBS_NOT_EMPTY: {', '.join(s['sn'] for s in sbs_steps)} still in SBS")
    return True, findings


def audit_one_project(root: Path, cfg: dict, slug: str) -> dict:
    proj_dir = resolve_path(root, cfg, "projects_dir") / slug
    findings: list[str] = []
    if not proj_dir.is_dir():
        return {"slug": slug, "verdict": "NEEDS REPAIR", "findings": [f"MISSING_PROJECT_DIR: {proj_dir}"]}

    core_files = {
        "readme": proj_dir / f"_README_{slug}.md",
        "plan": proj_dir / f"{slug}_plan.md",
        "sbs": proj_dir / f"{slug}_sbs.md",
        "log": proj_dir / f"{slug}_log.md",
    }
    for label, p in core_files.items():
        if not p.is_file():
            findings.append(f"MISSING_CORE_DOC: {p.name}")
            continue
        ok, dtg = validate_dtg_file(p)
        if not ok:
            findings.append(f"DTG_INVALID: {p.name}")
        text = p.read_text(encoding="utf-8")
        if label == "readme" and "**Goal:**" not in text:
            findings.append(f"GOAL_MISSING: {p.name} lacks **Goal:** line")
        if label in {"plan", "sbs"} and AMBIGUOUS_STEP_RE.search(text):
            findings.append(f"STEP_AMBIGUOUS: {p.name} uses banned 'Step N' phrasing (use SN)")
        for wl in WIKILINK_RE.findall(text):
            target = wl.split("|", 1)[0].strip()
            mem_dir = resolve_path(root, cfg, "memory_dir")
            if not (proj_dir / target).exists() and not (proj_dir / f"{target}.md").exists():
                if not (mem_dir / f"{target}.md").exists():
                    findings.append(f"BROKEN_WIKILINK: {p.name} -> [[{target}]]")

    plan_steps: dict[str, dict] = {}
    if core_files["plan"].is_file():
        for line in core_files["plan"].read_text(encoding="utf-8").splitlines():
            sline = line.strip()
            if BOLD_PLAN_STEP_RE.match(sline):
                findings.append(f"STEP_AMBIGUOUS: bolded step bullet in {core_files['plan'].name}: {sline[:40]}")
                continue
            m = PLAN_STEP_RE.match(sline)
            bullet = STEP_BULLET_RE.match(sline)
            if bullet and "✅" in sline and not (m and m.group(2) and "✅" not in m.group(3) + (m.group(4) or "")):
                findings.append(f"PLAN_CHECKMARK_MISPLACED: {bullet.group(1)} in plan (write `- {bullet.group(1)}. ✅ <title>`)")
            if m:
                sn, done_mark, title, run_on = m.groups()
                if sn in plan_steps:
                    findings.append(f"STEP_AMBIGUOUS: duplicate {sn} in plan")
                plan_steps[sn] = {
                    "done": bool(done_mark),
                    "title": title.strip(),
                    "run_on": (run_on or "").strip(),
                }
                if not done_mark and not run_on:
                    findings.append(f"RUN_ON_MISSING: {sn} in plan")
        if not plan_steps:
            findings.append("PLAN_STEP_INDEX_MISSING: no SN entries found")

    sbs_steps: list[dict] = []
    if core_files["sbs"].is_file():
        sbs_text = core_files["sbs"].read_text(encoding="utf-8")
        sections = re.split(r"(?=^##\s+S\d+(?:\.\d+)?\s+—)", sbs_text, flags=re.MULTILINE)
        for sec in sections:
            lines = sec.splitlines()
            if not lines:
                continue
            m = SBS_STEP_RE.match(lines[0].strip())
            if not m:
                continue
            sn, title = m.groups()
            has_run_on = "**Run on:**" in sec
            has_paste_or_record = ("**Paste:**" in sec) or ("**Record:**" in sec)
            has_observed = "**Observed:**" in sec
            obs_match = re.search(r"^\*\*Observed:\*\*(.*)$", sec, re.MULTILINE)
            obs_val = obs_match.group(1).strip() if obs_match else ""
            if not has_run_on:
                findings.append(f"RUN_ON_MISSING: {sn} in SBS")
            if not (has_paste_or_record and has_observed):
                findings.append(f"PASTE_CONTRACT_MISSING: {sn} in SBS")
            if sn not in plan_steps:
                findings.append(f"STEP_NOT_IN_PLAN: {sn}")
            elif plan_steps[sn]["done"]:
                findings.append(f"STEP_DONE_IN_SBS: {sn} marked done in plan but still in SBS")
            if obs_val:
                findings.append(f"EXECUTED_IN_SBS: {sn} has non-blank Observed:")
            sbs_steps.append({"sn": sn, "title": title.strip(), "executed_in_sbs": bool(obs_val)})

    archived, arch_findings = _archive_findings(core_files, plan_steps, sbs_steps)
    findings.extend(arch_findings)
    if archived:
        verdict = "ARCHIVED" if not findings else "ARCHIVED — with findings"
    else:
        verdict = "OPEN — ready" if not findings else "OPEN — with findings"
    if any(f.startswith(("MISSING_PROJECT_DIR", "MISSING_CORE_DOC", "PLAN_STEP_INDEX_MISSING")) for f in findings):
        verdict = "NEEDS REPAIR"

    return {
        "slug": slug,
        "verdict": verdict,
        "archived": archived,
        "plan_steps": plan_steps,
        "sbs_steps": sbs_steps,
        "findings": findings,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Audit 2mod1 project conformance and currency.")
    parser.add_argument("slug", nargs="?", help="Project slug.")
    parser.add_argument("--all", action="store_true", help="Audit all projects in projects_dir.")
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    custom_cmd = cfg.get("stores", {}).get("audit_project_cmd", "").strip()
    if cfg.get("stores", {}).get("project_store") == "custom" and custom_cmd:
        cmd = [custom_cmd, args.slug or "--all"]
        return subprocess.run(cmd, cwd=str(root)).returncode

    proj_root = resolve_path(root, cfg, "projects_dir")
    slugs: list[str] = []
    if args.all:
        if proj_root.is_dir():
            slugs = sorted(p.name for p in proj_root.iterdir() if p.is_dir() and not p.name.startswith("_"))
    elif args.slug:
        slugs = [args.slug.lstrip("#")]
    else:
        parser.error("Provide a project slug or --all")

    any_fail = False
    for slug in slugs:
        res = audit_one_project(root, cfg, slug)
        status = "CLEAN" if not res["findings"] else "FINDINGS"
        print(f"{res['verdict']}: {slug} ({status}, {len(res['findings'])} finding(s))")
        for f in res["findings"]:
            print(f"  - {f}")
        if res["findings"]:
            any_fail = True
    return 1 if any_fail else 0


if __name__ == "__main__":
    raise SystemExit(main())
