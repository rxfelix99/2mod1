#!/usr/bin/env python3
# DTG: 202612211903 | STATUS: CURRENT
"""A `guidance` key that is not a table (#2mod1_guided_mode S6.1, K1).

`guidance = "guided"` is an easy slip for `[guidance] level = "guided"`. Every reader must treat a non-table
`guidance` as an invalid setting: a one-line warning, and the standard level. Above all the PreToolUse hook
must keep its decision and exit code: Claude Code treats any exit other than 2 as a non-blocking error, so a
crash there lets a refused call through (every hard stop fails open). Each case compares with a sandbox at the
standard level and requires no traceback.
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from test_guidance_engine import EMIT, REPO_ROOT, Sandbox  # noqa: E402

BAD_VALUES = {"string": 'guidance = "guided"\n', "list": 'guidance = ["guided"]\n', "integer": "guidance = 1\n"}

WRITE_CONFIG_CLAUDE = ("pre_tool_use", "claude",
                       {"session_id": "s-k1", "tool_name": "Write",
                        "tool_input": {"file_path": "2mod1.toml", "content": "x"}})
WRITE_CONFIG_AGY = ("pre_tool_use", "agy",
                    {"conversationId": "c-k1", "toolCall": {"name": "write_file", "args": {"Path": "2mod1.toml"}}})
READ_CLAUDE = ("pre_tool_use", "claude",
               {"session_id": "s-k1", "tool_name": "Read", "tool_input": {"file_path": "README.md"}})
PROMPT_CLAUDE = ("user_prompt_submit", "claude",
                 {"session_id": "s-k1", "prompt": "my itinerary", "hook_event_name": "UserPromptSubmit"})
PROMPT_AGY = ("pre_invocation", "agy", {"conversationId": "c-k1", "invocationNum": 0, "lastUserInput": "my itinerary"})
HOOK_CASES = {"write_config_claude": WRITE_CONFIG_CLAUDE, "write_config_agy": WRITE_CONFIG_AGY,
              "read_claude": READ_CLAUDE, "prompt_claude": PROMPT_CLAUDE, "prompt_agy": PROMPT_AGY,
              "session_start_claude": ("session_start", "claude", {"session_id": "s-k1"}),
              "session_start_agy": ("session_start", "agy", {"conversationId": "c-k1"})}
EMIT_CASES = {"prompt_claude": PROMPT_CLAUDE, "prompt_agy": PROMPT_AGY,
              "session_start_claude": ("session_start", "claude", {"session_id": "s-k1"}),
              "session_start_agy": ("session_start", "agy", {"conversationId": "c-k1"}),
              "post_tool_use_claude": ("post_tool_use", "claude",
                                       {"session_id": "s-k1", "tool_name": "Skill", "tool_input": {"skill": "open-project"}}),
              "user_prompt_expansion_claude": ("user_prompt_expansion", "claude",
                                               {"session_id": "s-k1", "command_name": "open-project", "prompt": "x"})}


def _doc(text: str) -> dict:
    try:
        doc = json.loads(text.strip().splitlines()[-1]) if text.strip() else {}
    except ValueError:
        return {}
    return doc if isinstance(doc, dict) else {}


class ShapeCase(unittest.TestCase):
    def setUp(self) -> None:
        self.std = Sandbox("standard")
        self.addCleanup(self.std.close)

    def bad(self, toml: str) -> Sandbox:
        sb = Sandbox(None, toml)
        self.addCleanup(sb.close)
        return sb

    def script(self, sb: Sandbox, name: str, *args: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / name), *args], capture_output=True,
                              text=True, cwd=str(REPO_ROOT), env=sb.env())


class TestHooksKeepTheirDecision(ShapeCase):
    def test_run_hook_matches_the_standard_level(self) -> None:
        for vname, toml in BAD_VALUES.items():
            bad = self.bad(toml)
            for cname, (event, harness, payload) in HOOK_CASES.items():
                with self.subTest(value=vname, case=cname):
                    rc_s, out_s, _ = self.std.hook(event, harness, payload)
                    rc_b, out_b, err_b = bad.hook(event, harness, payload)
                    self.assertNotIn("Traceback", err_b)
                    self.assertEqual(rc_b, rc_s)
                    self.assertEqual(_doc(out_b).get("decision"), _doc(out_s).get("decision"))

    def test_a_refused_config_write_still_exits_2(self) -> None:
        bad = self.bad(BAD_VALUES["string"])
        rc, out, _ = bad.hook(*WRITE_CONFIG_CLAUDE)
        self.assertEqual(rc, 2)
        self.assertIn("PROTECTED_PATH_DENIED", out)

    def test_the_warning_says_guidance_must_be_a_table(self) -> None:
        bad = self.bad(BAD_VALUES["string"])
        _, _, err = bad.hook(*READ_CLAUDE)
        self.assertIn("[guidance]", err)
        self.assertIn("table", err)
        self.assertIn("standard", err)


class TestEmitGuidanceActsAsStandard(ShapeCase):
    def test_prints_nothing_and_exits_0(self) -> None:
        self.assertTrue(EMIT.is_file())
        for vname, toml in BAD_VALUES.items():
            bad = self.bad(toml)
            for cname, (event, harness, payload) in EMIT_CASES.items():
                with self.subTest(value=vname, case=cname):
                    rc, out, err = bad.emit(event, harness, payload)
                    self.assertNotIn("Traceback", err)
                    self.assertEqual((rc, out), (0, ""))


class TestScriptsDoNotCrash(ShapeCase):
    def test_verify_install_and_guide_user(self) -> None:
        for vname, toml in BAD_VALUES.items():
            bad = self.bad(toml)
            for args in (("verify-install.py",), ("guide-user.py", "level"), ("guide-user.py", "help")):
                with self.subTest(value=vname, args=args):
                    p = self.script(bad, *args)
                    self.assertNotIn("Traceback", p.stderr)
                    if args[-1] != "help":
                        self.assertIn("standard", p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
