#!/usr/bin/env python3
# DTG: 202612221417 | STATUS: CURRENT
"""Archived projects: audit-project.py and open-project.py report ARCHIVED, and close-project.py --archive writes
the README banner, the plan and SBS status lines and the log entry in one format, then verifies them."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SLUG = "sample_onboarding"
NOW = "202611201015"


def _run(ws: Path, script: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(ws / "scripts" / script), *args], cwd=str(ws), capture_output=True, text=True)


class ArchiveCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name) / "ws"
        shutil.copytree(REPO_ROOT, self.ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
        self.pdir = self.ws / "projects" / SLUG

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def p(self, kind: str) -> Path:
        return self.pdir / {"readme": f"_README_{SLUG}.md", "plan": f"{SLUG}_plan.md",
                            "sbs": f"{SLUG}_sbs.md", "log": f"{SLUG}_log.md"}[kind]

    def close_all_steps(self) -> None:
        plan = self.p("plan").read_text(encoding="utf-8")
        self.p("plan").write_text(plan.replace("- S0. ", "- S0. ✅ ").replace("- S1. ", "- S1. ✅ "), encoding="utf-8")
        sbs = self.p("sbs").read_text(encoding="utf-8")
        self.p("sbs").write_text(sbs.split("## S0 —")[0], encoding="utf-8")
        log = self.p("log").read_text(encoding="utf-8")
        self.p("log").write_text(log + "\n## 202611180937 · S0 ✅\n- Verified.\n\n## 202611180940 · S1 ✅\n- Verified.\n", encoding="utf-8")

    def snapshot(self) -> dict[str, str]:
        return {k: self.p(k).read_text(encoding="utf-8") for k in ("readme", "plan", "sbs", "log")}


class TestArchiveWrites(ArchiveCase):
    def test_archive_writes_the_defined_format_and_verifies(self) -> None:
        self.close_all_steps()
        res = _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "facts moved to memory/feedback_x.md", "--now", NOW)
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("ARCHIVE_OK", res.stdout)
        readme = self.p("readme").read_text(encoding="utf-8")
        self.assertIn("> **ARCHIVED 2026-11-20**", readme)
        self.assertIn("| lifecycle | ::archive |", readme)
        self.assertIn("| status | ::archive — archived 2026-11-20. |", readme)
        for kind in ("plan", "sbs"):
            self.assertIn("**Status:** ::archive — archived 2026-11-20.", self.p(kind).read_text(encoding="utf-8"))
        log = self.p("log").read_text(encoding="utf-8")
        self.assertIn(f"## {NOW} — Project Archived", log)
        self.assertIn("- Steps closed: S0, S1.", log)
        self.assertIn("- Rule 11: facts moved to memory/feedback_x.md", log)
        for kind in ("readme", "plan", "sbs", "log"):
            self.assertTrue(self.p(kind).read_text(encoding="utf-8").startswith(f"<!-- DTG: {NOW} -->"), kind)

    def test_open_steps_refuse_and_write_nothing(self) -> None:
        before = self.snapshot()
        res = _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", NOW)
        self.assertEqual(res.returncode, 1)
        self.assertIn("ARCHIVE_REFUSED", res.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_sbs_step_left_refuses(self) -> None:
        self.close_all_steps()
        self.p("sbs").write_text(self.p("sbs").read_text(encoding="utf-8") + "## S1 — left over\n", encoding="utf-8")
        before = self.snapshot()
        res = _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", NOW)
        self.assertEqual(res.returncode, 1)
        self.assertEqual(self.snapshot(), before)

    def test_unlogged_step_refuses(self) -> None:
        self.close_all_steps()
        log = self.p("log").read_text(encoding="utf-8")
        self.p("log").write_text(log.replace("## 202611180940 · S1 ✅\n", ""), encoding="utf-8")
        before = self.snapshot()
        res = _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", NOW)
        self.assertEqual(res.returncode, 1)
        self.assertIn("LOG_MISSING_STEP: S1", res.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_blank_rule11_refuses(self) -> None:
        self.close_all_steps()
        before = self.snapshot()
        res = _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "  ", "--now", NOW)
        self.assertNotEqual(res.returncode, 0)
        self.assertEqual(self.snapshot(), before)

    def test_archive_and_step_are_exclusive(self) -> None:
        res = _run(self.ws, "close-project.py", SLUG, "--archive", "--step", "S0", "--rule11", "x")
        self.assertEqual(res.returncode, 2)

    def test_second_archive_is_a_no_op(self) -> None:
        self.close_all_steps()
        self.assertEqual(_run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", NOW).returncode, 0)
        before = self.snapshot()
        res = _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", "202611201030")
        self.assertEqual(res.returncode, 0, res.stdout + res.stderr)
        self.assertIn("already archived", res.stdout)
        self.assertEqual(self.snapshot(), before)


class TestArchivedVerdict(ArchiveCase):
    def test_open_and_audit_report_archived(self) -> None:
        self.close_all_steps()
        self.assertEqual(_run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", NOW).returncode, 0)
        op = _run(self.ws, "open-project.py", SLUG)
        self.assertEqual(op.returncode, 0, op.stdout + op.stderr)
        self.assertTrue(op.stdout.startswith(f"ARCHIVED ({SLUG})"), op.stdout)
        self.assertNotIn("OPEN", op.stdout)
        au = _run(self.ws, "audit-project.py", SLUG)
        self.assertEqual(au.returncode, 0, au.stdout)
        self.assertTrue(au.stdout.startswith(f"ARCHIVED: {SLUG} (CLEAN"), au.stdout)

    def test_hand_tagged_archive_without_banner_is_flagged(self) -> None:
        self.close_all_steps()
        readme = self.p("readme").read_text(encoding="utf-8")
        self.p("readme").write_text(readme.replace("| lifecycle | ::current |", "| lifecycle | ::archive |"), encoding="utf-8")
        au = _run(self.ws, "audit-project.py", SLUG)
        self.assertEqual(au.returncode, 1)
        self.assertIn("ARCHIVED — with findings", au.stdout)
        self.assertIn("ARCHIVE_BANNER_MISSING", au.stdout)
        self.assertIn("ARCHIVE_LOG_MISSING", au.stdout)

    def test_banner_on_a_live_project_is_flagged(self) -> None:
        readme = self.p("readme").read_text(encoding="utf-8")
        self.p("readme").write_text(readme.replace(f"# Project: {SLUG}\n", f"# Project: {SLUG}\n\n> **ARCHIVED 2026-11-20**\n"), encoding="utf-8")
        au = _run(self.ws, "audit-project.py", SLUG)
        self.assertIn("ARCHIVE_LIFECYCLE_MISMATCH", au.stdout)

    def test_archived_with_open_steps_is_flagged(self) -> None:
        self.close_all_steps()
        self.assertEqual(_run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", NOW).returncode, 0)
        plan = self.p("plan").read_text(encoding="utf-8")
        self.p("plan").write_text(plan.replace("- S1. ✅ ", "- S1. "), encoding="utf-8")
        au = _run(self.ws, "audit-project.py", SLUG)
        self.assertIn("ARCHIVED_WITH_OPEN_STEPS: S1", au.stdout)

    def test_live_project_still_opens_ready(self) -> None:
        op = _run(self.ws, "open-project.py", SLUG)
        self.assertIn("OPEN — ready", op.stdout)


if __name__ == "__main__":
    unittest.main()
