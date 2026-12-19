#!/usr/bin/env python3
# DTG: 202612181653 | STATUS: CURRENT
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


def raw_control_lines(text: str) -> list[int]:
    """1-based numbers of the lines holding a raw control (Cc), line or paragraph separator (Zl, Zp) or format
    (Cf) character, tab excepted."""
    import unicodedata

    found = []
    for ln, line in enumerate(text.split("\n"), 1):
        if any(ch != "\t" and unicodedata.category(ch) in ("Cc", "Zl", "Zp", "Cf") for ch in line):
            found.append(ln)
    return found


class TestNoRawControlCharacters(unittest.TestCase):
    """Text files carry no raw control, line-separator or bidi/zero-width format characters: a raw U+2028 or
    U+2029 splits lines in splitlines() readers, and a raw bidi override reads differently from its source. Such
    characters are written as escape text (for example backslash-u-2-0-2-8) instead."""

    def test_detector_flags_each_category(self) -> None:
        self.assertEqual(raw_control_lines("ok\tfine\nplain"), [])
        self.assertEqual(raw_control_lines("a\x07b"), [1])            # Cc
        self.assertEqual(raw_control_lines("x\nline\u2028sep"), [2])  # Zl
        self.assertEqual(raw_control_lines("p\u2029"), [1])            # Zp
        self.assertEqual(raw_control_lines("bidi\u202e text"), [1])   # Cf (bidi override)
        self.assertEqual(raw_control_lines("zero\u200bwidth"), [1])   # Cf (zero-width space)

    def test_tracked_text_files_have_no_raw_controls(self) -> None:
        listed = subprocess.run(["git", "-C", str(REPO_ROOT), "ls-files", "-z"], capture_output=True, check=True)
        hits: list[str] = []
        for rel in filter(None, listed.stdout.decode("utf-8").split("\0")):
            raw = (REPO_ROOT / rel).read_bytes()
            if b"\x00" in raw:
                continue  # binary
            text = raw.decode("utf-8", errors="replace")
            hits += [f"{rel}:{ln}" for ln in raw_control_lines(text)]
        self.assertEqual(hits, [], "raw control or format characters in text files")


if __name__ == "__main__":
    unittest.main()
