#!/usr/bin/env python3
# DTG: 202611180937 | STATUS: CURRENT
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestSyncSkills(unittest.TestCase):
    def test_sync_skills_and_collision_guard(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            proc = subprocess.run([sys.executable, str(ws / "scripts" / "sync-skills.py")], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            chk = subprocess.run([sys.executable, str(ws / "scripts" / "sync-skills.py"), "--check"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(chk.returncode, 0, chk.stderr)
            self.assertTrue((ws / ".claude" / "skills" / "open-project" / "SKILL.md").is_file())
            self.assertTrue((ws / ".agents" / "skills" / "open-project" / "SKILL.md").is_file())

            # Unlisted overlay collision must fail with rc=2
            ovl_skill = ws / "overlay" / "skills" / "open-project"
            ovl_skill.mkdir(parents=True, exist_ok=True)
            (ovl_skill / "SKILL.md").write_text("---\nname: open-project\ndescription: \"x\"\nharness: \"both\"\n---\n# Override\n", encoding="utf-8")
            coll = subprocess.run([sys.executable, str(ws / "scripts" / "sync-skills.py")], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(coll.returncode, 2)


if __name__ == "__main__":
    unittest.main()
