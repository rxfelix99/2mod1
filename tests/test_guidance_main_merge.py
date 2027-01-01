#!/usr/bin/env python3
# DTG: 202612311633 | STATUS: CURRENT
"""Guided mode against what v0.11.0 to v0.12.2 changed: the off-watch write guard, step evidence and the
user-layer wording. The lints check commands and keys, not whether a lesson still describes the behaviour."""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from test_guidance_engine import LABEL, Sandbox  # noqa: E402

SHIPPED = json.loads((REPO_ROOT / "guidance" / "catalogue.json").read_text(encoding="utf-8"))
TWO_MODEL = '\n[workspace]\nmode = "2mod"\n\n[hard_stops]\nindex_method_read_gate = false\n'


def lesson(name: str) -> dict[str, str]:
    """Section name -> text of one shipped lesson."""
    text = (REPO_ROOT / "guidance" / "lessons" / f"{name}.md").read_text(encoding="utf-8")
    parts = text.split("\n## ")
    return {p.split("\n", 1)[0].strip(): p.split("\n", 1)[1] for p in parts[1:]}


class TestOffWatchRefusalIsExplained(unittest.TestCase):
    def call(self, level: str, harness: str, watch: str | None) -> tuple[int, dict]:
        """One write to AGENTS.md in 2mod mode; `watch` None leaves no marker, so the guard cannot tell."""
        sb = Sandbox(level, extra_toml=TWO_MODEL, catalogue=SHIPPED)
        self.addCleanup(sb.close)
        marker = sb.overlay / "WATCH.md"
        if watch:
            marker.write_text(f"# Watch State\n\n**On watch: {watch}**\n", encoding="utf-8")
        toml = sb.overlay / "2mod1.overlay.toml"
        toml.write_text(toml.read_text(encoding="utf-8") + f'\n[paths]\nwatch_marker_file = "{marker}"\n', encoding="utf-8")
        target = str(REPO_ROOT / "AGENTS.md")
        payload = {"session_id": "s-ow", "tool_name": "Write", "tool_input": {"file_path": target, "content": "x"}}
        if harness == "agy":
            payload = {"conversationId": "c-ow", "toolCall": {
                "name": "write_to_file", "args": {"TargetFile": target, "CodeContent": "x"}}}
        rc, out, err = sb.hook("pre_tool_use", harness, payload)
        self.assertTrue(out.strip(), err)
        return rc, json.loads(out.strip().splitlines()[-1])

    def refuse(self, level: str) -> tuple[int, dict]:
        return self.call(level, "claude", "Solon")

    def test_antigravity_gets_the_labelled_explanation(self) -> None:
        rc, doc = self.call("guided", "agy", "Scipio")
        self.assertEqual((rc, doc["decision"]), (0, "deny"))
        self.assertTrue(doc["reason"].startswith("OFF_WATCH_WRITE_DENIED"), doc)
        self.assertIn(LABEL, doc["reason"])
        self.assertIn("refusal.off-watch-write", doc["reason"])

    def test_a_guard_that_cannot_tell_passes_with_its_advisory_only(self) -> None:
        rc, doc = self.call("guided", "agy", None)
        self.assertEqual((rc, doc["decision"]), (0, "ask"))
        self.assertTrue(doc["reason"].startswith("OFF_WATCH_NOT_CHECKED"), doc)
        self.assertNotIn(LABEL, doc["reason"])
        rc, doc = self.call("guided", "claude", None)
        self.assertEqual(rc, 0)
        self.assertIn("OFF_WATCH_NOT_CHECKED", doc["hookSpecificOutput"]["additionalContext"])
        self.assertNotIn("systemMessage", doc)

    def test_guided_names_the_reason_and_the_setting(self) -> None:
        rc, doc = self.refuse("guided")
        self.assertEqual(rc, 2)
        self.assertTrue(doc["reason"].startswith("OFF_WATCH_WRITE_DENIED"), doc)
        self.assertIn("refusal.off-watch-write", doc.get("systemMessage", ""))
        self.assertIn("block_off_watch_writes", doc.get("systemMessage", ""))

    def test_standard_refuses_the_same_and_adds_nothing(self) -> None:
        rc, doc = self.refuse("standard")
        self.assertEqual(rc, 2)
        self.assertEqual(doc["decision"], "block")
        self.assertTrue(doc["reason"].startswith("OFF_WATCH_WRITE_DENIED"), doc)
        self.assertNotIn("systemMessage", doc)


class TestLessonsMatchTheBehaviour(unittest.TestCase):
    def test_projects_names_both_parts_of_the_evidence(self) -> None:
        for level, text in lesson("projects").items():
            with self.subTest(level=level):
                self.assertIn("**Run by:**", text)
                self.assertIn("fenced", text)

    def test_projects_archives_with_the_command(self) -> None:
        self.assertIn("--archive --rule11", lesson("projects")["more"])

    def test_verify_setup_does_not_claim_isolation_from_the_user_layer(self) -> None:
        whole = (REPO_ROOT / "guidance" / "lessons" / "verify-setup.md").read_text(encoding="utf-8")
        for claim in ("loads everything from this folder", "Nothing loads from", "nothing loads from outside"):
            self.assertNotIn(claim, whole)
        self.assertIn("user layer", lesson("verify-setup")["more"])

    def test_relief_by_hand_writes_the_turnover_first(self) -> None:
        sections = {k: v for k, v in lesson("watch-relief").items() if "By hand" in v}
        self.assertEqual(set(sections), {"more", "some"})
        for level, text in sections.items():
            with self.subTest(level=level):
                by_hand = text.split("By hand", 1)[1]
                self.assertIn("turnover", by_hand)
                self.assertLess(by_hand.find("turnover"), by_hand.find("watch.py --set"))

    def test_verify_setup_names_the_guidance_line(self) -> None:
        self.assertIn("`guidance:` line", lesson("verify-setup")["more"])

    def test_cli_reference_names_the_consent_outputs(self) -> None:
        ref = (REPO_ROOT / "docs" / "reference" / "04_cli_scripts_reference.md").read_text(encoding="utf-8")
        row = next(x for x in ref.splitlines() if x.startswith("| `check-hard-stops.py`"))
        for name in ("CONSENT_ASK", "CONSENT_DENIED_HEADLESS", "permissionDecision", "force_ask"):
            self.assertIn(name, row)


if __name__ == "__main__":
    unittest.main()
