#!/usr/bin/env python3
# DTG: 202611221740 | STATUS: CURRENT
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestMemoryAndCaps(unittest.TestCase):
    def test_memory_banks_clean(self) -> None:
        proc = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "check-memory-banks.py")], cwd=str(REPO_ROOT), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr + proc.stdout)
        self.assertIn("MEMORY_OK", proc.stdout)

    def test_always_on_file_caps(self) -> None:
        self.assertLessEqual((REPO_ROOT / "AGENTS.md").stat().st_size, 15000)
        self.assertLessEqual((REPO_ROOT / "CLAUDE.md").stat().st_size, 5000)
        self.assertLessEqual((REPO_ROOT / "GEMINI.md").stat().st_size, 5000)
        self.assertLessEqual((REPO_ROOT / ".agents" / "rules" / "roleplay_law.md").stat().st_size, 5000)

    def test_retrieve_prompt_memories_identifier_and_json_stdin(self) -> None:
        payload = json.dumps({"prompt": "check scripts/extract-personality.py P1"})
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "retrieve-prompt-memories.py")],
            cwd=str(REPO_ROOT),
            input=payload,
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("Contextual Memory Pointers", proc.stdout)
        self.assertIn("reference_personality_extraction_logic", proc.stdout)


if __name__ == "__main__":
    unittest.main()
