#!/usr/bin/env python3
# DTG: 202612221452 | STATUS: CURRENT
"""The workspace turns off Claude Code auto memory (2mod1 keeps its own memory_dir), and the docs no longer claim
that nothing loads from ~/.claude or ~/.gemini."""
from __future__ import annotations

import json
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
DOCS = [REPO_ROOT / "README.md", REPO_ROOT / "docs" / "operations" / "00_what_2mod1_does_for_you.md",
        REPO_ROOT / "docs" / "operations" / "03_connecting_harnesses_and_agents.md"]


class TestUserLayer(unittest.TestCase):
    def test_auto_memory_is_off_in_project_settings(self) -> None:
        settings = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        self.assertIs(settings.get("autoMemoryEnabled"), False)

    def test_docs_drop_the_reads_nothing_claim(self) -> None:
        for p in DOCS:
            text = p.read_text(encoding="utf-8")
            with self.subTest(doc=p.name):
                self.assertNotIn("reads nothing by default from", text)
                self.assertNotIn("Workspace-only loading", text)
                self.assertNotIn("confirm only workspace", text)

    def test_chapter_0_names_the_user_layer(self) -> None:
        text = DOCS[1].read_text(encoding="utf-8")
        for item in ("CLAUDE.md", "skills", "connectors", "MCP", "autoMemoryEnabled"):
            self.assertIn(item, text)


if __name__ == "__main__":
    unittest.main()
