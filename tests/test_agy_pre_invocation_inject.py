#!/usr/bin/env python3
# DTG: 202612181617 | STATUS: CURRENT
"""Antigravity drops plain text printed by a PreInvocation hook; only an injectSteps document reaches the model.

run-hook.py pre_invocation --harness agy must therefore print exactly one JSON document of the form
{"injectSteps": [{"ephemeralMessage": "..."}]} that carries everything the core and overlay hooks printed,
and print nothing when they printed nothing. The claude path keeps plain text (Claude Code reads it).
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
RUN_HOOK = REPO_ROOT / "scripts" / "run-hook.py"

import importlib.util  # noqa: E402

_spec = importlib.util.spec_from_file_location("run_hook", RUN_HOOK)
RH = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(RH)


class TestAgyInjectSteps(unittest.TestCase):
    def test_plain_text_becomes_one_inject_document(self) -> None:
        out = RH.agy_inject_document(["DTG=202601010000\n", "MEMORY POINTERS:\n  - a\n"])
        doc = json.loads(out)
        steps = doc["injectSteps"]
        self.assertEqual(len(steps), 1)
        msg = steps[0]["ephemeralMessage"]
        self.assertIn("DTG=202601010000", msg)
        self.assertIn("MEMORY POINTERS:", msg)
        self.assertIn("  - a", msg)

    def test_nothing_printed_gives_no_document(self) -> None:
        self.assertEqual(RH.agy_inject_document(["", "\n  \n"]), "")

    def test_existing_inject_documents_are_merged_not_nested(self) -> None:
        pre = json.dumps({"injectSteps": [{"ephemeralMessage": "already structured"}]})
        doc = json.loads(RH.agy_inject_document([pre + "\n", "plain\n"]))
        msgs = [s["ephemeralMessage"] for s in doc["injectSteps"]]
        self.assertIn("already structured", msgs)
        self.assertTrue(any("plain" in m for m in msgs))
        self.assertFalse(any("injectSteps" in m for m in msgs))

    def test_live_dispatch_prints_a_single_json_document_for_agy(self) -> None:
        proc = subprocess.run([sys.executable, str(RUN_HOOK), "pre_invocation", "--harness", "agy"],
                              cwd=str(REPO_ROOT / ".agents"), input="{}", capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        doc = json.loads(proc.stdout)  # one document, nothing else on stdout
        self.assertTrue(doc["injectSteps"])
        self.assertIn("DTG=", doc["injectSteps"][0]["ephemeralMessage"])

    def test_claude_path_keeps_plain_text(self) -> None:
        proc = subprocess.run([sys.executable, str(RUN_HOOK), "user_prompt_submit", "--harness", "claude"],
                              cwd=str(REPO_ROOT), input="{}", capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("DTG=", proc.stdout)
        self.assertNotIn("injectSteps", proc.stdout)


if __name__ == "__main__":
    unittest.main()
