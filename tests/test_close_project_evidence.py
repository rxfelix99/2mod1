#!/usr/bin/env python3
# DTG: 202612291708 | STATUS: CURRENT
"""close-project.py --step refuses a log entry without a **Run by:** line or a non-empty fenced block of the
step's output: a bare heading is not evidence."""
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
SLUG = "sample_onboarding"
FENCE = "```"
GOOD = f"## 202611180937 · S0 ✅\n**Run by:** Scipio\n{FENCE}text\nVERIFY_OK: claude_always_on=1B\n{FENCE}\n"


class _EvidenceCase(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.ws = Path(self._tmp.name) / "ws"
        shutil.copytree(REPO_ROOT, self.ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
        pdir = self.ws / "projects" / SLUG
        self.log = pdir / f"{SLUG}_log.md"
        plan = pdir / f"{SLUG}_plan.md"
        plan.write_text(plan.read_text(encoding="utf-8").replace("- S0. ", "- S0. ✅ "), encoding="utf-8")
        sbs = pdir / f"{SLUG}_sbs.md"
        t = sbs.read_text(encoding="utf-8")
        sbs.write_text(t.split("## S0 —")[0] + "## S1 —" + t.split("## S1 —")[1], encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    def close(self, entry: str) -> subprocess.CompletedProcess:
        self.log.write_text(self.log.read_text(encoding="utf-8") + "\n" + entry, encoding="utf-8")
        return subprocess.run([sys.executable, str(self.ws / "scripts" / "close-project.py"), SLUG, "--step", "S0"],
                              cwd=str(self.ws), capture_output=True, text=True)

    def fresh(self) -> None:
        self.tearDown()
        self.setUp()


class TestStepEvidence(_EvidenceCase):
    def test_full_entry_closes(self) -> None:
        res = self.close(GOOD)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("CLOSE_OK", res.stdout)

    def test_bare_heading_refuses_on_both_fields(self) -> None:
        res = self.close("## 202611180937 · S0 ✅\n- Verified.\n")
        self.assertEqual(res.returncode, 1)
        self.assertIn("LOG_RUN_BY_MISSING: S0", res.stderr)
        self.assertIn("LOG_EVIDENCE_MISSING: S0", res.stderr)

    def test_empty_fence_refuses(self) -> None:
        res = self.close(f"## 202611180937 · S0 ✅\n**Run by:** Scipio\n{FENCE}\n\n{FENCE}\n")
        self.assertEqual(res.returncode, 1)
        self.assertIn("LOG_EVIDENCE_MISSING: S0", res.stderr)
        self.assertNotIn("LOG_RUN_BY_MISSING", res.stderr)

    def test_unclosed_fence_refuses(self) -> None:
        res = self.close(f"## 202611180937 · S0 ✅\n**Run by:** Scipio\n{FENCE}\nVERIFY_OK\n")
        self.assertEqual(res.returncode, 1)
        self.assertIn("LOG_EVIDENCE_MISSING: S0", res.stderr)

    def test_indented_code_block_is_not_a_fence(self) -> None:
        block = "".join(f"    {line}\n" for line in (FENCE, "VERIFY_OK", FENCE))
        res = self.close(f"## 202611180937 · S0 ✅\n**Run by:** Scipio\n\n{block}")
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn("LOG_EVIDENCE_MISSING: S0", res.stderr)

    def test_blank_or_placeholder_run_by_refuses(self) -> None:
        for who in ("", "<who ran it>"):
            with self.subTest(who=who):
                self.fresh()
                res = self.close(GOOD.replace("Scipio", who))
                self.assertEqual(res.returncode, 1)
                self.assertIn("LOG_RUN_BY_MISSING: S0", res.stderr)

    def test_evidence_in_another_step_does_not_count(self) -> None:
        other = f"## 202611180930 · S1\n**Run by:** Scipio\n{FENCE}\nout\n{FENCE}\n\n"
        res = self.close(other + "## 202611180937 · S0 ✅\n- Verified.\n")
        self.assertEqual(res.returncode, 1)
        self.assertIn("LOG_EVIDENCE_MISSING: S0", res.stderr)
        self.assertIn("LOG_RUN_BY_MISSING: S0", res.stderr)

    def test_fenced_heading_is_not_an_entry_boundary(self) -> None:
        entry = f"## 202611180937 · S0 ✅\n{FENCE}text\n## not a heading\nout\n{FENCE}\n**Run by:** Scipio\n"
        res = self.close(entry)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_template_log_documents_both_fields(self) -> None:
        text = (REPO_ROOT / "projects" / "_template" / "template_log.md").read_text(encoding="utf-8")
        self.assertIn("**Run by:**", text)
        self.assertIn("fenced block", text)


class TestStepEvidenceReviewFixes(_EvidenceCase):
    """Peer review 202612221451 (findings 1-6)."""

    def refuse(self, entry: str, code: str) -> None:
        res = self.close(entry)
        self.assertEqual(res.returncode, 1, res.stdout)
        self.assertIn(code, res.stderr)

    def accept(self, entry: str) -> None:
        res = self.close(entry)
        self.assertEqual(res.returncode, 0, res.stderr)

    def test_split_evidence_across_two_entries_refuses(self) -> None:
        self.refuse("## 202611180935 · S0\n**Run by:** Scipio\n\n"
                    f"## 202611180937 · S0 ✅\n{FENCE}\nok\n{FENCE}\n", "LOG_EVIDENCE_SPLIT: S0")

    def test_run_by_inside_the_output_does_not_count(self) -> None:
        self.refuse(f"## 202611180937 · S0 ✅\n{FENCE}text\n**Run by:** Scipio\n{FENCE}\n", "LOG_RUN_BY_MISSING: S0")

    def test_unclosed_fence_in_an_earlier_entry_does_not_hide_the_step(self) -> None:
        self.accept(f"## 202611180930 · S1\n{FENCE}\nnever closed\n\n" + GOOD)

    def test_a_step_named_in_passing_is_not_its_entry(self) -> None:
        self.refuse(f"## 202611180937 · S1 (after S0) ✅\n**Run by:** Scipio\n{FENCE}\nok\n{FENCE}\n", "LOG_MISSING_STEP: S0")

    def test_tab_after_hashes_starts_an_entry(self) -> None:
        self.accept(GOOD.replace("## 2026", "##\t2026"))

    def test_inline_triple_backticks_open_no_fence(self) -> None:
        self.accept(f"## 202611180937 · S0 ✅\n{FENCE}echo ok{FENCE}\n**Run by:** Scipio\n{FENCE}\nok\n{FENCE}\n")

    def test_tab_indented_fence_is_not_a_fence(self) -> None:
        self.refuse(f"## 202611180937 · S0 ✅\n**Run by:** Scipio\n\t{FENCE}\n\tok\n\t{FENCE}\n", "LOG_EVIDENCE_MISSING: S0")

    def test_tilde_and_longer_fences_count(self) -> None:
        self.accept("## 202611180937 · S0 ✅\n**Run by:** Scipio\n~~~\nok\n~~~\n")
        self.fresh()
        self.accept(f"## 202611180937 · S0 ✅\n**Run by:** Scipio\n````md\n{FENCE}\ninner\n{FENCE}\n````\n")

    def test_whitespace_only_fence_refuses(self) -> None:
        self.refuse(f"## 202611180937 · S0 ✅\n**Run by:** Scipio\n{FENCE}\n   \n{FENCE}\n", "LOG_EVIDENCE_MISSING: S0")

    def test_bulleted_run_by_counts(self) -> None:
        self.accept(GOOD.replace("**Run by:**", "- **Run by:**"))

    def test_run_by_alone_refuses_on_evidence_only(self) -> None:
        res = self.close("## 202611180937 · S0 ✅\n**Run by:** Scipio\n")
        self.assertIn("LOG_EVIDENCE_MISSING: S0", res.stderr)
        self.assertNotIn("LOG_RUN_BY_MISSING", res.stderr)


if __name__ == "__main__":
    unittest.main()
