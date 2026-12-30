#!/usr/bin/env python3
# DTG: 202612291708 | STATUS: CURRENT
"""Archived projects: audit-project.py and open-project.py report ARCHIVED, and close-project.py --archive writes
the README banner, the plan and SBS status lines and the log entry in one format, then verifies them."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import stat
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
        self.close_all_steps()
        self.p("plan").write_text(self.p("plan").read_text(encoding="utf-8").replace("- S1. ✅ ", "- S1. "), encoding="utf-8")
        before = self.snapshot()
        res = _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", NOW)
        self.assertEqual(res.returncode, 1)
        self.assertIn("ARCHIVE_REFUSED: OPEN_STEPS: S1", res.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_sbs_step_left_refuses(self) -> None:
        self.close_all_steps()
        self.p("sbs").write_text(self.p("sbs").read_text(encoding="utf-8") + "## S1 — left over\n", encoding="utf-8")
        before = self.snapshot()
        res = _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", NOW)
        self.assertEqual(res.returncode, 1)
        self.assertIn("ARCHIVE_REFUSED: SBS_NOT_EMPTY: S1", res.stderr)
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


class TestArchiveGuards(ArchiveCase):
    def archive(self) -> subprocess.CompletedProcess:
        return _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", NOW)

    def test_sbs_step_in_an_archived_project_is_flagged(self) -> None:
        self.close_all_steps()
        self.assertEqual(self.archive().returncode, 0)
        sbs = self.p("sbs").read_text(encoding="utf-8")
        self.p("sbs").write_text(sbs + "\n## S1 — left over\n", encoding="utf-8")
        au = _run(self.ws, "audit-project.py", SLUG)
        self.assertEqual(au.returncode, 1)
        self.assertIn("ARCHIVED_SBS_NOT_EMPTY: S1", au.stdout)

    def test_missing_archive_status_line_is_flagged(self) -> None:
        self.close_all_steps()
        self.assertEqual(self.archive().returncode, 0)
        for kind in ("plan", "sbs"):
            with self.subTest(kind=kind):
                kept = self.p(kind).read_text(encoding="utf-8")
                self.p(kind).write_text(kept.replace("**Status:** ::archive — archived 2026-11-20.\n", ""), encoding="utf-8")
                au = _run(self.ws, "audit-project.py", SLUG)
                self.assertEqual(au.returncode, 1)
                self.assertIn(f"ARCHIVE_STATUS_MISSING: {self.p(kind).name}", au.stdout)
                self.p(kind).write_text(kept, encoding="utf-8")

    def test_missing_lifecycle_row_refuses_and_writes_nothing(self) -> None:
        self.close_all_steps()
        readme = self.p("readme").read_text(encoding="utf-8")
        self.p("readme").write_text(re.sub(r"^\| lifecycle \|.*\n", "", readme, flags=re.M), encoding="utf-8")
        before = self.snapshot()
        res = self.archive()
        self.assertEqual(res.returncode, 1)
        self.assertIn("ARCHIVE_REFUSED: LIFECYCLE_ROW_MISSING", res.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_custom_store_receives_the_call_and_nothing_local_is_written(self) -> None:
        hook = Path(self._tmp.name) / "close_hook.py"
        hook.write_text(f"#!{sys.executable}\nimport json, sys\nprint(json.dumps(sys.argv[1:]))\nsys.exit(7)\n", encoding="utf-8")
        hook.chmod(0o755)
        (self.ws / "overlay").mkdir()
        (self.ws / "overlay" / "2mod1.overlay.toml").write_text(
            f'[stores]\nproject_store = "custom"\nclose_project_cmd = "{hook}"\n', encoding="utf-8")
        self.close_all_steps()
        before = self.snapshot()
        for args, forwarded in ((("--archive", "--rule11", "two words"), ["--archive", "--rule11", "two words"]),
                                (("--step", "S0"), ["--step", "S0"])):
            with self.subTest(args=args):
                res = _run(self.ws, "close-project.py", SLUG, *args)
                self.assertEqual(res.returncode, 7, res.stdout + res.stderr)
                self.assertEqual(json.loads(res.stdout), [SLUG, *forwarded])
        self.assertEqual(self.snapshot(), before)


class TestArchiveReviewFixes(ArchiveCase):
    """Peer review 202612221423 (findings 1-7)."""

    def archive(self, now: str = NOW) -> subprocess.CompletedProcess:
        return _run(self.ws, "close-project.py", SLUG, "--archive", "--rule11", "x", "--now", now)

    def test_banner_sits_right_under_the_title(self) -> None:
        self.close_all_steps()
        self.assertEqual(self.archive().returncode, 0)
        lines = self.p("readme").read_text(encoding="utf-8").split("\n")
        i = lines.index(f"# Project: {SLUG}")
        self.assertEqual(lines[i + 1:i + 3], ["", "> **ARCHIVED 2026-11-20**"])
        plan = self.p("plan").read_text(encoding="utf-8").split("\n")
        j = next(n for n, x in enumerate(plan) if x.startswith("# "))
        self.assertEqual(plan[j + 2], "**Status:** ::archive — archived 2026-11-20.")

    def test_existing_status_line_is_replaced_not_duplicated(self) -> None:
        self.close_all_steps()
        plan = self.p("plan").read_text(encoding="utf-8")
        self.p("plan").write_text(plan.replace(f"# Project Plan: {SLUG}\n", f"# Project Plan: {SLUG}\n\n- **Status:** active\n"), encoding="utf-8")
        self.assertEqual(self.archive().returncode, 0)
        text = self.p("plan").read_text(encoding="utf-8")
        self.assertNotIn("active", text)
        self.assertEqual(text.count("**Status:**"), 1)

    def test_missing_title_refuses_and_writes_nothing(self) -> None:
        self.close_all_steps()
        self.p("sbs").write_text(self.p("sbs").read_text(encoding="utf-8").replace(f"# Project SBS: {SLUG}\n", ""), encoding="utf-8")
        before = self.snapshot()
        res = self.archive()
        self.assertEqual(res.returncode, 1)
        self.assertIn("TITLE_MISSING", res.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_fenced_banner_and_status_do_not_count(self) -> None:
        readme = self.p("readme").read_text(encoding="utf-8")
        example = "\n```markdown\n> **ARCHIVED 2026-11-20**\n| lifecycle | ::archive |\n```\n"
        self.p("readme").write_text(readme + example, encoding="utf-8")
        op = _run(self.ws, "open-project.py", SLUG)
        self.assertIn("OPEN — ready", op.stdout)
        self.close_all_steps()
        self.assertEqual(self.archive().returncode, 0)
        text = self.p("readme").read_text(encoding="utf-8")
        self.assertTrue(text.endswith(example), "the fenced example must be left as written")
        self.assertEqual(text.count("> **ARCHIVED 2026-11-20**"), 2)

    def test_backticked_and_capitalized_lifecycle_archives(self) -> None:
        self.close_all_steps()
        readme = self.p("readme").read_text(encoding="utf-8")
        self.p("readme").write_text(readme.replace("| lifecycle | ::current |", "| Lifecycle | `::current` (active) |"), encoding="utf-8")
        res = self.archive()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("| lifecycle | ::archive |", self.p("readme").read_text(encoding="utf-8"))

    def test_missing_status_row_is_inserted(self) -> None:
        self.close_all_steps()
        readme = self.p("readme").read_text(encoding="utf-8")
        self.p("readme").write_text(re.sub(r"^\| status \|.*\n", "", readme, flags=re.M), encoding="utf-8")
        self.assertEqual(self.archive().returncode, 0)
        self.assertIn("| lifecycle | ::archive |\n| status | ::archive — archived 2026-11-20. |", self.p("readme").read_text(encoding="utf-8"))

    def test_stale_status_row_is_an_audit_finding(self) -> None:
        self.close_all_steps()
        self.assertEqual(self.archive().returncode, 0)
        readme = self.p("readme").read_text(encoding="utf-8")
        self.p("readme").write_text(readme.replace("| status | ::archive — archived 2026-11-20. |", "| status | active |"), encoding="utf-8")
        au = _run(self.ws, "audit-project.py", SLUG)
        self.assertEqual(au.returncode, 1)
        self.assertIn("ARCHIVE_STATUS_ROW_STALE", au.stdout)

    def test_partly_archived_project_is_completed(self) -> None:
        self.close_all_steps()
        readme = self.p("readme").read_text(encoding="utf-8")
        self.p("readme").write_text(readme.replace("| lifecycle | ::current |", "| lifecycle | ::archive |"), encoding="utf-8")
        op = _run(self.ws, "open-project.py", SLUG)
        self.assertTrue(op.stdout.startswith(f"ARCHIVED — with findings ({SLUG})"), op.stdout)
        self.assertIn("Findings:", op.stdout)
        res = self.archive()
        self.assertEqual(res.returncode, 0, res.stderr)
        au = _run(self.ws, "audit-project.py", SLUG)
        self.assertTrue(au.stdout.startswith(f"ARCHIVED: {SLUG} (CLEAN"), au.stdout)

    def test_bom_file_is_refused_by_the_audit_before_any_write(self) -> None:
        self.close_all_steps()
        p = self.p("plan")
        p.write_bytes(b"\xef\xbb\xbf" + p.read_bytes())
        before = self.snapshot()
        res = self.archive()
        self.assertEqual(res.returncode, 1)
        self.assertIn("DTG_INVALID", res.stderr)
        self.assertEqual(self.snapshot(), before)

    def test_crlf_and_mode_are_kept(self) -> None:
        self.close_all_steps()
        p = self.p("plan")
        p.write_bytes(p.read_bytes().replace(b"\n", b"\r\n"))
        os.chmod(p, 0o600)
        res = self.archive()
        self.assertEqual(res.returncode, 0, res.stderr)
        raw = p.read_bytes()
        self.assertTrue(raw.startswith(b"<!-- DTG: " + NOW.encode() + b" -->\r\n"), raw[:60])
        self.assertEqual(raw.count(b"<!-- DTG:"), 1)
        self.assertNotIn(b"\n", raw.replace(b"\r\n", b""))
        self.assertEqual(stat.S_IMODE(p.stat().st_mode), 0o600)

    def test_all_lists_archived_as_clean(self) -> None:
        self.close_all_steps()
        self.assertEqual(self.archive().returncode, 0)
        au = _run(self.ws, "audit-project.py", "--all")
        self.assertIn(f"ARCHIVED: {SLUG} (CLEAN", au.stdout)

    def test_failed_rename_leaves_every_document_unchanged(self) -> None:
        self.close_all_steps()
        before = self.snapshot()
        spec = importlib.util.spec_from_file_location("close_project_rollback", self.ws / "scripts" / "close-project.py")
        mod = importlib.util.module_from_spec(spec)
        assert spec and spec.loader
        spec.loader.exec_module(mod)
        real, calls = os.replace, []

        def flaky(src, dst):
            calls.append(dst)
            if len(calls) == 3:
                raise OSError("disk full")
            return real(src, dst)

        old_cwd = os.getcwd()
        os.chdir(self.ws)
        mod.os.replace = flaky
        try:
            root, cfg, _ = mod.load_config()
            code = mod.archive_project(root, cfg, SLUG, "x", NOW)
        finally:
            mod.os.replace = real
            os.chdir(old_cwd)
        self.assertEqual(code, 1)
        self.assertEqual(len(calls), 3)
        self.assertEqual(self.snapshot(), before)
        self.assertEqual(sorted(x.name for x in self.pdir.iterdir() if x.name.endswith(".archive-tmp")), [])


if __name__ == "__main__":
    unittest.main()
