#!/usr/bin/env python3
# DTG: 202611180938 | STATUS: CURRENT
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestFts5Index(unittest.TestCase):
    def test_rebuild_and_search(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            reb = subprocess.run([sys.executable, str(ws / "scripts" / "index-store.py"), "--rebuild"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(reb.returncode, 0, reb.stderr)
            self.assertIn("FTS5_INDEX_OK", reb.stdout)

            srch = subprocess.run([sys.executable, str(ws / "scripts" / "index-store.py"), "--search", "epistemic", "--json"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(srch.returncode, 0, srch.stderr)
            hits = json.loads(srch.stdout)
            self.assertGreater(len(hits), 0)


if __name__ == "__main__":
    unittest.main()
