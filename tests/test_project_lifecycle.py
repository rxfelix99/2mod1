#!/usr/bin/env python3
# DTG: 202612221425 | STATUS: CURRENT
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestProjectLifecycle(unittest.TestCase):
    def test_open_and_close_project(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            op = subprocess.run([sys.executable, str(ws / "scripts" / "open-project.py"), "sample_onboarding"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(op.returncode, 0, op.stderr)
            self.assertIn("OPEN — ready", op.stdout)

            # Closing before logging S0 must fail
            cl_fail = subprocess.run([sys.executable, str(ws / "scripts" / "close-project.py"), "sample_onboarding", "--step", "S0"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(cl_fail.returncode, 1)

            # Perform valid closure edits
            pdir = ws / "projects" / "sample_onboarding"
            log_p = pdir / "sample_onboarding_log.md"
            log_p.write_text(log_p.read_text(encoding="utf-8") + "\n## 202611180937 · S0 ✅\n**Run by:** Scipio\n```text\nVERIFY_OK\n```\n", encoding="utf-8")
            plan_p = pdir / "sample_onboarding_plan.md"
            plan_p.write_text(plan_p.read_text(encoding="utf-8").replace("- S0. ", "- S0. ✅ "), encoding="utf-8")
            sbs_p = pdir / "sample_onboarding_sbs.md"
            sbs_text = sbs_p.read_text(encoding="utf-8")
            sbs_p.write_text(sbs_text.split("## S1 —")[0].split("## S0 —")[0] + "## S1 —" + sbs_text.split("## S1 —")[1], encoding="utf-8")

            cl_ok = subprocess.run([sys.executable, str(ws / "scripts" / "close-project.py"), "sample_onboarding", "--step", "S0"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(cl_ok.returncode, 0, cl_ok.stderr)

    def test_audit_accepts_record_contract_and_flags_missing_goal(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            pdir = ws / "projects" / "sample_onboarding"
            sbs_p = pdir / "sample_onboarding_sbs.md"
            sbs_p.write_text(sbs_p.read_text(encoding="utf-8").replace("**Paste:**", "**Record:**"), encoding="utf-8")
            au_ok = subprocess.run([sys.executable, str(ws / "scripts" / "audit-project.py"), "sample_onboarding"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(au_ok.returncode, 0, au_ok.stdout + au_ok.stderr)

            readme_p = pdir / "_README_sample_onboarding.md"
            readme_p.write_text(readme_p.read_text(encoding="utf-8").replace("**Goal:**", "Goal:"), encoding="utf-8")
            au_fail = subprocess.run([sys.executable, str(ws / "scripts" / "audit-project.py"), "sample_onboarding"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(au_fail.returncode, 1)
            self.assertIn("GOAL_MISSING", au_fail.stdout)


if __name__ == "__main__":
    unittest.main()
