#!/usr/bin/env python3
# DTG: 202611211146 | STATUS: CURRENT
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestPersonalityP1P7(unittest.TestCase):
    def test_fail_closed_without_transcripts(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "extract-personality.py"), "--agent", "exec_b"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)
        self.assertIn("FAIL_CLOSED", proc.stderr)

    def test_claude_synthetic_extraction_filters_noise(self) -> None:
        fx = REPO_ROOT / "tests" / "fixtures" / "claude_2_1_304_synthetic.jsonl"
        proc = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "extract-personality.py"),
                "--agent",
                "exec_b",
                "--transcript",
                str(fx),
                "--allow-any-cwd",
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        data = json.loads(proc.stdout)
        self.assertEqual(data["human_turns"], 1)
        self.assertEqual(data["assistant_turns"], 1)
        self.assertEqual(data["turns"][0]["text"], "Verify the watch state.")
        self.assertEqual(data["turns"][1]["text"], "Watch state is Solon.")

    def test_agy_synthetic_requires_workspace_confirm(self) -> None:
        fx = REPO_ROOT / "tests" / "fixtures" / "agy_1_5_11_synthetic.jsonl"
        fail = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "extract-personality.py"), "--agent", "exec_a", "--transcript", str(fx)],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(fail.returncode, 2)

        ok = subprocess.run(
            [
                sys.executable,
                str(REPO_ROOT / "scripts" / "extract-personality.py"),
                "--agent",
                "exec_a",
                "--transcript",
                str(fx),
                "--confirm-workspace",
                REPO_ROOT.name,
                "--json",
            ],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(ok.returncode, 0, ok.stderr)
        data = json.loads(ok.stdout)
        self.assertEqual(data["human_turns"], 1)
        self.assertEqual(data["turns"][0]["text"], "Check the memory bank caps.")

    def test_starter_templates_pass_check_cap(self) -> None:
        import shutil
        import tempfile

        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            subprocess.run([sys.executable, str(ws / "scripts" / "setup-2mod1.py"), "--mode", "2mod"], cwd=str(ws), check=True, capture_output=True)
            for agent in ("exec_a", "exec_b"):
                proc = subprocess.run(
                    [sys.executable, str(ws / "scripts" / "extract-personality.py"), "--agent", agent, "--check-cap"],
                    cwd=str(ws),
                    capture_output=True,
                    text=True,
                )
                self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
                self.assertIn("CAP_OK", proc.stdout)


if __name__ == "__main__":
    unittest.main()
