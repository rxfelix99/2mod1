#!/usr/bin/env python3
# DTG: 202611180938 | STATUS: CURRENT
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestOverlayAndUpgrade(unittest.TestCase):
    def test_upstream_merge_ff_only_with_populated_overlay_and_override_skills(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            upstream = Path(tmp) / "upstream"
            shutil.copytree(REPO_ROOT, upstream, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills", "__pycache__", ".pytest_cache"))
            subprocess.run(["git", "init", "-b", "main", str(upstream)], check=True, capture_output=True)
            subprocess.run(["git", "-C", str(upstream), "config", "user.name", "Tester"], check=True)
            subprocess.run(["git", "-C", str(upstream), "config", "user.email", "tester@example.invalid"], check=True)
            subprocess.run(["git", "-C", str(upstream), "add", "."], check=True)
            subprocess.run(["git", "-C", str(upstream), "commit", "-m", "init: clean-room baseline"], check=True, capture_output=True)

            user_ws = Path(tmp) / "user_ws"
            subprocess.run(["git", "clone", str(upstream), str(user_ws)], check=True, capture_output=True)

            # Initialize 2mod1 overlay
            subprocess.run([sys.executable, str(user_ws / "scripts" / "setup-2mod1.py"), "--mode", "2mod"], cwd=str(user_ws), check=True, capture_output=True)

            # Populate custom overlay with override_skills and new skill
            ovl = user_ws / "overlay"
            (ovl / "2mod1.overlay.toml").write_text(
                '[workspace]\nmode = "2mod"\n\n'
                '[paths]\nmemory_dir = "overlay/memory"\npersonality_dir = "overlay/personality"\n'
                'projects_dir = "overlay/projects"\nreviews_dir = "overlay/reviews"\nwatch_marker_file = "overlay/WATCH.md"\n\n'
                '[overlay]\noverride_skills = ["open-project"]\n',
                encoding="utf-8",
            )
            (ovl / "OVERLAY_LAW.md").write_text("# Custom Overlay\nLoad sentinel: SENTINEL-OVERLAY-user1\n", encoding="utf-8")
            (ovl / "skills" / "user-skill").mkdir(parents=True, exist_ok=True)
            (ovl / "skills" / "user-skill" / "SKILL.md").write_text("---\nname: user-skill\ndescription: \"u\"\nharness: \"both\"\n---\n# User Skill\n", encoding="utf-8")
            (ovl / "skills" / "open-project").mkdir(parents=True, exist_ok=True)
            (ovl / "skills" / "open-project" / "SKILL.md").write_text("---\nname: open-project\ndescription: \"custom\"\nharness: \"both\"\n---\n# Custom Open Project\n", encoding="utf-8")

            subprocess.run([sys.executable, str(user_ws / "scripts" / "sync-skills.py")], cwd=str(user_ws), check=True, capture_output=True)
            subprocess.run([sys.executable, str(user_ws / "scripts" / "watch.py"), "--set", "scipio"], cwd=str(user_ws), check=True, capture_output=True)

            # Assert zero dirty tracked files in outer repo
            st = subprocess.run(["git", "-C", str(user_ws), "status", "--porcelain"], capture_output=True, text=True, check=True)
            self.assertEqual(st.stdout.strip(), "", f"Dirty tracked files: {st.stdout}")

            # Simulate upstream commit modifying core skeleton files
            agents_p = upstream / "AGENTS.md"
            agents_p.write_text(agents_p.read_text(encoding="utf-8").replace("# 2mod1 Shared Law", "# 2mod1 Shared Law v1.1"), encoding="utf-8")
            subprocess.run(["git", "-C", str(upstream), "add", "AGENTS.md"], check=True)
            subprocess.run(["git", "-C", str(upstream), "commit", "-m", "upstream: update AGENTS.md"], check=True, capture_output=True)

            # Fast-forward merge in user workspace
            subprocess.run(["git", "-C", str(user_ws), "fetch", "origin"], check=True, capture_output=True)
            merge = subprocess.run(["git", "-C", str(user_ws), "merge", "--ff-only", "origin/main"], capture_output=True, text=True)
            self.assertEqual(merge.returncode, 0, merge.stderr)

            # Re-sync and verify
            subprocess.run([sys.executable, str(user_ws / "scripts" / "sync-skills.py")], cwd=str(user_ws), check=True, capture_output=True)
            ver = subprocess.run([sys.executable, str(user_ws / "scripts" / "verify-install.py")], cwd=str(user_ws), capture_output=True, text=True)
            self.assertEqual(ver.returncode, 0, ver.stdout + ver.stderr)
            self.assertIn("# Custom Open Project", (user_ws / ".claude" / "skills" / "open-project" / "SKILL.md").read_text(encoding="utf-8"))
            self.assertTrue((user_ws / ".agents" / "skills" / "user-skill" / "SKILL.md").is_file())


if __name__ == "__main__":
    unittest.main()
