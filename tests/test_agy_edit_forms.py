#!/usr/bin/env python3
# DTG: 202701010143 | STATUS: CURRENT
"""The stamp checks read every form of an Antigravity edit call.

`edit_file` sends Target and Replacement, or an `Edits` list of such pairs (which can arrive as JSON text);
`multi_replace_file_content` sends `ReplacementChunks`. Dates are fixed in the past and "now" is pinned.
"""
from __future__ import annotations

import json
import os
import sys
import tempfile
import unittest
from datetime import datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest.mock import patch

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
_spec = spec_from_file_location("check_dtg_stamps_edit_forms", REPO_ROOT / "scripts" / "check-dtg-stamps.py")
DTG = module_from_spec(_spec)
_spec.loader.exec_module(DTG)

NOW = datetime(2019, 1, 2, 15, 30)
LATER = "201901021800"
GOOD = {"Target": "a", "Replacement": "b"}
BAD = {"Target": "old", "Replacement": "note " + LATER}
CHUNK = {"TargetContent": "old", "ReplacementContent": "note " + LATER}


class TestAgyEditForms(unittest.TestCase):
    def _future(self, tool: str, args: dict) -> str:
        return DTG.check_future_dtg_deny(tool, {"Path": "x.md", **args}, now=NOW) or ""

    def test_every_form_of_added_text_is_read(self) -> None:
        for tool, args in (
            ("edit_file", BAD),
            ("edit_file", {"Edits": [GOOD, BAD]}),
            ("edit_file", {"Edits": json.dumps([GOOD, BAD])}),
            ("edit_file", {"Edits": BAD}),
            ("edit_file", {"Edits": "[broken " + LATER}),
            ("edit_file", {"Edits": ["text " + LATER]}),
            ("edit_file", {**GOOD, "Edits": [BAD]}),
            ("edit_file", {**BAD, "Edits": [GOOD]}),
            ("replace_file_content", CHUNK),
            ("multi_replace_file_content", {"ReplacementChunks": [CHUNK]}),
            ("multi_replace_file_content", {"ReplacementChunks": json.dumps([CHUNK])}),
            ("multi_replace_file_content", {"Edits": [GOOD], "ReplacementChunks": [CHUNK]}),
        ):
            with self.subTest(tool=tool, args=args):
                self.assertIn("FUTURE_DTG_DENIED", self._future(tool, args))

    def test_harmless_and_odd_forms_pass(self) -> None:
        kept = {"Target": "see " + LATER, "Replacement": "see " + LATER + " again"}
        for args in ({"Edits": [GOOD, GOOD]}, {"Edits": []}, {"Edits": [7, None]}, {"Edits": 7}, {"Edits": [kept]}, {}):
            with self.subTest(args=args):
                self.assertEqual(self._future("edit_file", args), "")

    def test_claude_edits_are_unchanged(self) -> None:
        self.assertEqual(DTG.added_text("Edit", {"old_string": "a", "new_string": "b"}), ("b", "a"))
        self.assertEqual(DTG.added_text("MultiEdit", {"edits": [{"old_string": "a", "new_string": "b"}] * 2}),
                         ("b\nb", "a\na"))

    def test_untraced_header_in_a_list_is_denied(self) -> None:
        with tempfile.TemporaryDirectory() as tmp, patch.dict(os.environ, {"TWOMOD1_DTG_STATE_DIR": tmp}):
            DTG.record_date_reading("run_command", {"CommandLine": "date +%Y%m%d%H%M"}, "s", now=NOW)
            header = "<!-- DTG: {} -->"
            for tool, key, pair in (("edit_file", "Edits", ("Target", "Replacement")),
                                    ("multi_replace_file_content", "ReplacementChunks",
                                     ("TargetContent", "ReplacementContent"))):
                for stamp, denied in (("201901021200", True), ("201901021530", False)):
                    edits = [GOOD, dict(zip(pair, ("old", header.format(stamp))))]
                    for value in (edits, json.dumps(edits)):
                        with self.subTest(tool=tool, stamp=stamp, form=type(value).__name__):
                            msg = DTG.check_header_dtg_trace(tool, {"TargetFile": "x.md", key: value}, "s", "", tmp) or ""
                            self.assertEqual("UNTRACED_HEADER_DTG_DENIED" in msg, denied)


if __name__ == "__main__":
    unittest.main()
