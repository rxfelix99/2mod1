#!/usr/bin/env python3
# DTG: 202611180938 | STATUS: CURRENT
from __future__ import annotations

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestLeakScrub(unittest.TestCase):
    def test_builtin_and_blocklist_detection(self) -> None:
        blocklist = REPO_ROOT / "tests" / "fixtures" / "sample_blocklist.txt"
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "clean.md").write_text("# Clean document\n", encoding="utf-8")
            ok = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "check-leak-scrub.py"), "--root", str(d), "--blocklist", str(blocklist)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

            sample_ip = ".".join(["192", "168", "1", "10"])
            (d / "dirty.md").write_text(f"Host internal-host-42 uses secret_codename_alpha at {sample_ip}\n", encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "check-leak-scrub.py"), "--root", str(d), "--blocklist", str(blocklist)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertIn("LEAK_SCRUB_FAIL", bad.stdout)

    def test_missing_blocklist_fails_closed(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "check-leak-scrub.py"), "--blocklist", "/nonexistent/blocklist.txt"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)


if __name__ == "__main__":
    unittest.main()
