#!/usr/bin/env python3
# DTG: 202612171555 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify step closure for a 2mod1 project.")
    parser.add_argument("slug", help="Project slug.")
    parser.add_argument("--step", required=True, help="Step identifier (e.g. S0).")
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    slug = args.slug.lstrip("#")
    if cfg.get("stores", {}).get("project_store") == "custom":
        cmd = cfg.get("stores", {}).get("close_project_cmd", "").strip()
        if cmd:
            return subprocess.run([cmd, slug, "--step", args.step], cwd=str(root)).returncode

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
    if not log_p.is_file() or not re.search(rf"^##[ \t]+.*\b{sn_re}(?!\.\d)\b", log_p.read_text(encoding="utf-8"), re.MULTILINE):
        errors.append(f"LOG_MISSING_STEP: {sn} lacks a level-2 heading in {log_p.name}")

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

    print(f"CLOSE_OK: {slug} {sn} verified in log, marked ✅ in plan, and removed from SBS.")
    return 0


def _main_with_offer() -> int:
    rc = main()
    if rc == 0:
        try:
            from lib.guidance import offer_after_script
            offer_after_script("close-project")  # guided, terminal only, stderr only (spec §4)
        except Exception:
            pass
    return rc


if __name__ == "__main__":
    raise SystemExit(_main_with_offer())
