#!/usr/bin/env python3
# DTG: 202611211146 | STATUS: CURRENT
from __future__ import annotations

import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

try:
    import tomllib  # type: ignore[import-not-found]
except ModuleNotFoundError:
    tomllib = None  # type: ignore[assignment]

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from lib.config import _fallback_toml_loads  # noqa: E402


class TestConfigAndWatch(unittest.TestCase):
    @unittest.skipIf(tomllib is None, "tomllib requires Python 3.11+")
    def test_tomllib_matches_fallback_parser(self) -> None:
        assert tomllib is not None
        text = (REPO_ROOT / "2mod1.toml").read_text(encoding="utf-8")
        self.assertEqual(tomllib.loads(text), _fallback_toml_loads(text))

    @unittest.skipIf(tomllib is None, "tomllib requires Python 3.11+")
    def test_overlay_example_tomllib_matches_fallback(self) -> None:
        assert tomllib is not None
        text = (REPO_ROOT / "overlay.example" / "2mod1.overlay.toml").read_text(encoding="utf-8")
        self.assertEqual(tomllib.loads(text), _fallback_toml_loads(text))

    def test_duplicate_watch_marker_refused(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            ovl = ws / "overlay"
            ovl.mkdir(parents=True, exist_ok=True)
            (ovl / "WATCH.md").write_text("**On watch: Solon**\n", encoding="utf-8")
            # Inject duplicate marker into AGENTS.md
            agents = ws / "AGENTS.md"
            agents.write_text(agents.read_text(encoding="utf-8") + "\n**On watch: Scipio**\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(ws / "scripts" / "watch.py"), "--status"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("DUPLICATE_WATCH_MARKER", proc.stderr)

    def test_raw_clone_check_writer_requires_setup(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            proc = subprocess.run([sys.executable, str(ws / "scripts" / "watch.py"), "--check-writer", "scipio"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 1)
            self.assertIn("SETUP_REQUIRED", proc.stderr)

    def test_setup_switches_existing_mode_to_2mod(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            p1 = subprocess.run([sys.executable, str(ws / "scripts" / "setup-2mod1.py"), "--mode", "1mod", "--harness", "claude"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(p1.returncode, 0, p1.stderr)
            p2 = subprocess.run([sys.executable, str(ws / "scripts" / "setup-2mod1.py"), "--mode", "2mod"], cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(p2.returncode, 0, p2.stderr)
            self.assertIn("mode=2mod", p2.stdout)


if __name__ == "__main__":
    unittest.main()
