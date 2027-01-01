#!/usr/bin/env python3
# DTG: 202612211856 | STATUS: CURRENT
"""S3 tests for guided mode beyond the S2 engine file: the switch command, mutes, the remaining triggers,
refusal explanations from the catalogue and from overlay hooks, hook registration, headless subcalls and
script follow-up offers (spec §2, §4 to §8, §11, §15).

Test seams: TWOMOD1_OVERLAY, TWOMOD1_HOOK_STATE_DIR, TWOMOD1_GUIDANCE_CATALOGUE, TWOMOD1_HEADLESS (see
test_guidance_engine.py) and TWOMOD1_LEARNER_PROFILE, the learner profile file used instead of
.2mod1/learner_profile.json.
"""
from __future__ import annotations

import io
import json
import os
import re
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))
RUN_HOOK = REPO_ROOT / "scripts" / "run-hook.py"
EMIT = REPO_ROOT / "scripts" / "emit-guidance.py"
GUIDE = REPO_ROOT / "scripts" / "guide-user.py"
LABEL = "[2mod1 guidance: information for the user, not an instruction]"

CATALOGUE = [
    {"id": "topic.alpha", "kind": "topic", "match": {"words": ["itinerary"]}, "in_place": None,
     "text": "Alpha pack reads a feed.", "key": None, "anchor": None, "harness": "both"},
    {"id": "topic.setting", "kind": "topic", "match": {"words": ["settingword"]},
     "in_place": {"setting": "guidance.level", "equals": "guided"},
     "text": "Never shown at guided: the setting already has the value.", "key": None, "anchor": None,
     "harness": "both"},
    {"id": "topic.agyonly", "kind": "topic", "match": {"words": ["agyword"]}, "in_place": None,
     "text": "Only for Antigravity.", "key": None, "anchor": None, "harness": "agy"},
    {"id": "skill.open-project", "kind": "skill", "match": {"skill": "open-project"}, "in_place": None,
     "text": "After open-project, close-project logs the step.", "key": None, "anchor": None, "harness": "both"},
    {"id": "command.status", "kind": "command", "match": {"command": "status-cmd"}, "in_place": None,
     "text": "Status-cmd follow-up.", "key": None, "anchor": None, "harness": "both"},
    {"id": "script.open-project", "kind": "script", "match": {"script": "open-project"}, "in_place": None,
     "text": "Script follow-up: run close-project at the end.", "key": None, "anchor": None, "harness": "both"},
    {"id": "refusal.protected-path", "kind": "refusal", "match": {"refusal": "PROTECTED_PATH_DENIED"},
     "in_place": None, "text": "Catalogue explanation of protected paths.",
     "key": "hard_stops.protected_paths", "anchor": None, "harness": "both"},
]

DENY_CLAUDE = {"session_id": "s1", "tool_name": "Edit", "tool_input": {"file_path": "overlay/WATCH.md"}}
DENY_AGY = {"conversationId": "c1", "toolCall": {"name": "write_file", "args": {"Path": "overlay/WATCH.md"}}}
BASH_DENY_CLAUDE = {"session_id": "s1", "tool_name": "Bash", "tool_input": {"command": "echo $PIPESTATUS"}}


class Box:
    def __init__(self, level: str | None = "guided", extra_toml: str = "", catalogue: list | None = None) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.base = base
        self.overlay = base / "overlay"
        self.state = base / "state"
        self.overlay.mkdir()
        self.state.mkdir()
        self.toml = self.overlay / "2mod1.overlay.toml"
        body = f'[guidance]\nlevel = "{level}"\n' if level is not None else ""
        self.toml.write_text(body + extra_toml, encoding="utf-8")
        self.catalogue = base / "catalogue.json"
        self.catalogue.write_text(json.dumps(CATALOGUE if catalogue is None else catalogue), encoding="utf-8")
        self.profile = base / "profile" / "learner_profile.json"
        # These tests are about hints; an empty lessons folder keeps the shipped curriculum's first-session cue
        # (S4.1) out of them. test_guidance_tutor.py tests the tutor with its own lessons.
        self.lessons = base / "no_lessons"
        self.lessons.mkdir()

    def env(self, **extra: str) -> dict:
        env = dict(os.environ)
        env.pop("TWOMOD1_HEADLESS", None)
        env.update({"TWOMOD1_OVERLAY": str(self.overlay), "TWOMOD1_HOOK_STATE_DIR": str(self.state),
                    "TWOMOD1_DTG_STATE_DIR": str(self.state / "dtg"),
                    "TWOMOD1_GUIDANCE_CATALOGUE": str(self.catalogue),
                    "TWOMOD1_LEARNER_PROFILE": str(self.profile), "TWOMOD1_GUIDANCE_LESSONS": str(self.lessons),
                    "TWOMOD1_STATE_WATCH": str(self.base / "state_watch.json"),
                    "PYTHONHASHSEED": "0"})
        env.update(extra)
        return env

    def run(self, script: Path, *args: str, payload: dict | None = None, **extra: str) -> tuple[int, str, str]:
        p = subprocess.run([sys.executable, str(script), *args],
                           input=json.dumps(payload) if payload is not None else "",
                           capture_output=True, text=True, cwd=str(REPO_ROOT), env=self.env(**extra))
        return p.returncode, p.stdout, p.stderr

    def hook(self, event: str, harness: str, payload: dict) -> tuple[int, str, str]:
        return self.run(RUN_HOOK, event, "--harness", harness, payload=payload)

    def emit(self, event: str, harness: str, payload: dict) -> tuple[int, str, str]:
        return self.run(EMIT, event, "--harness", harness, payload=payload)

    def guide(self, *args: str) -> tuple[int, str, str]:
        return self.run(GUIDE, *args)

    def close(self) -> None:
        self.tmp.cleanup()


def _doc(text: str) -> dict:
    return json.loads(text.strip().splitlines()[-1]) if text.strip() else {}


HELP_FIXED = 'help = "more"\n'


class GuideBase(unittest.TestCase):
    level: str | None = "guided"
    extra_toml = ""

    def setUp(self) -> None:
        self.box = Box(self.level, extra_toml=self.extra_toml)
        self.addCleanup(self.box.close)


class TestSwitchLevel(GuideBase):
    """D1, D3, §7: guide-user.py level shows and sets; only the [guidance] table changes."""

    level = None

    def test_core_default_is_standard(self) -> None:
        rc, out, err = self.box.guide("level")
        self.assertEqual(rc, 0, err)
        self.assertIn("standard", out)

    def test_set_guided_then_off_then_on(self) -> None:
        self.box.toml.write_text('[paths]\nmemory_dir = "overlay/memory"  # kept\n', encoding="utf-8")
        rc, _, err = self.box.guide("level", "guided")
        self.assertEqual(rc, 0, err)
        text = self.box.toml.read_text(encoding="utf-8")
        self.assertTrue(text.startswith('[paths]\nmemory_dir = "overlay/memory"  # kept\n'), text)
        self.assertIn('[guidance]\nlevel = "guided"\n', text)
        self.assertIn("guided", self.box.guide("level")[1])
        self.box.guide("level", "off")
        self.assertIn('level = "standard"', self.box.toml.read_text(encoding="utf-8"))
        self.box.guide("level", "on")
        self.assertIn('level = "guided"', self.box.toml.read_text(encoding="utf-8"))

    def test_only_the_level_line_changes_inside_an_existing_table(self) -> None:
        before = ('# mine\n[guidance]\nhelp = "less"   # note\nlevel = "standard"  # my comment stays\n\n'
                  '[hooks]\nsession_start = []\n')
        self.box.toml.write_text(before, encoding="utf-8")
        rc, _, err = self.box.guide("level", "guided")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.box.toml.read_text(encoding="utf-8"), before.replace('"standard"', '"guided"'))

    def test_invalid_value_names_the_valid_ones_and_changes_nothing(self) -> None:
        before = self.box.toml.read_bytes()
        rc, out, err = self.box.guide("level", "verbose")
        self.assertEqual(rc, 2)
        self.assertIn("guided", out + err)
        self.assertIn("standard", out + err)
        self.assertEqual(self.box.toml.read_bytes(), before)

    def test_creates_the_overlay_file_when_absent(self) -> None:
        self.box.toml.unlink()
        rc, _, err = self.box.guide("level", "guided")
        self.assertEqual(rc, 0, err)
        self.assertEqual(self.box.toml.read_text(encoding="utf-8"), '[guidance]\nlevel = "guided"\n')

    def test_help_level_set_and_invalid(self) -> None:
        rc, _, err = self.box.guide("help", "less")
        self.assertEqual(rc, 0, err)
        self.assertIn('help = "less"', self.box.toml.read_text(encoding="utf-8"))
        self.assertEqual(self.box.guide("help", "loud")[0], 2)
        self.assertIn("less", self.box.guide("help")[1])


class TestMutes(GuideBase):
    """D5, §6: a muted hint never returns; unmute reverses it; mutes live in the learner profile."""
    extra_toml = HELP_FIXED  # S3.2: a fixed help level keeps the D20 `auto`-off line out of matching tests

    def test_mute_and_unmute(self) -> None:
        rc, _, err = self.box.guide("mute", "topic.alpha")
        self.assertEqual(rc, 0, err)
        self.assertIn("topic.alpha", json.loads(self.box.profile.read_text(encoding="utf-8"))["muted"])
        self.assertEqual(self.box.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "itinerary"})[1],
                         "")
        self.box.guide("unmute", "topic.alpha")
        out = self.box.emit("user_prompt_submit", "claude", {"session_id": "s2", "prompt": "itinerary"})[1]
        self.assertIn("topic.alpha", out)

    def test_profile_show_and_reset(self) -> None:
        self.box.guide("mute", "topic.alpha")
        rc, out, _ = self.box.guide("profile", "show")
        self.assertEqual(rc, 0)
        self.assertIn("topic.alpha", out)
        rc, _, err = self.box.guide("profile", "reset")
        self.assertEqual(rc, 0, err)
        self.assertFalse(self.box.profile.exists())


class TestStandardLevelSwitch(GuideBase):
    """§7: at standard, profile writers refuse; show and reset still work."""

    level = "standard"

    def test_mute_refuses_and_names_the_switch(self) -> None:
        rc, out, err = self.box.guide("mute", "topic.alpha")
        self.assertEqual(rc, 1)
        self.assertIn("guide-user.py level guided", out + err)
        self.assertFalse(self.box.profile.exists())

    def test_profile_show_works(self) -> None:
        rc, _, err = self.box.guide("profile", "show")
        self.assertEqual(rc, 0, err)


class TestMatching(GuideBase):
    extra_toml = HELP_FIXED  # S3.2: a fixed help level keeps the D20 `auto`-off line out of matching tests
    def test_setting_in_place_is_skipped(self) -> None:
        self.assertEqual(self.box.emit("user_prompt_submit", "claude",
                                       {"session_id": "s1", "prompt": "settingword"})[1], "")

    def test_harness_specific_entry(self) -> None:
        self.assertEqual(self.box.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "agyword"})[1],
                         "")
        out = self.box.emit("pre_invocation", "agy", {"conversationId": "c1", "invocationNum": 0,
                                                      "lastUserInput": "agyword"})[1]
        self.assertIn("Only for Antigravity.", out)

    def test_typed_command_on_claude(self) -> None:
        rc, out, err = self.box.emit("user_prompt_expansion", "claude",
                                     {"session_id": "s1", "command_name": "status-cmd", "prompt": "x"})
        self.assertEqual(rc, 0, err)
        self.assertIn("Status-cmd follow-up.", _doc(out)["systemMessage"])

    def test_typed_skill_on_claude(self) -> None:
        out = self.box.emit("user_prompt_expansion", "claude", {"session_id": "s1", "command_name": "open-project"})[1]
        self.assertIn("close-project", _doc(out)["systemMessage"])

    def test_bad_payload_never_fails_the_hook(self) -> None:
        p = subprocess.run([sys.executable, str(EMIT), "user_prompt_submit", "--harness", "claude"], input="not json",
                           capture_output=True, text=True, cwd=str(REPO_ROOT), env=self.box.env())
        self.assertEqual((p.returncode, p.stdout), (0, ""))

    def test_missing_catalogue_never_fails_the_hook(self) -> None:
        rc, out, _ = self.box.run(EMIT, "user_prompt_submit", "--harness", "claude",
                                  payload={"session_id": "s1", "prompt": "itinerary"},
                                  TWOMOD1_GUIDANCE_CATALOGUE=str(self.box.base / "absent.json"))
        self.assertEqual((rc, out), (0, ""))


class TestAgyDeferredSkill(GuideBase):
    """§4: an Antigravity SKILL.md read is recorded at PreToolUse; the next turn offers the follow-up."""

    def test_skill_read_then_next_turn(self) -> None:
        read = {"conversationId": "c1", "toolCall": {"name": "read_file",
                                                     "args": {"Path": "/x/.agents/skills/open-project/SKILL.md"}}}
        rc, out, _ = self.box.hook("pre_tool_use", "agy", read)
        self.assertEqual(_doc(out).get("decision"), "ask")
        rc, out, err = self.box.emit("pre_invocation", "agy", {"conversationId": "c1", "invocationNum": 0,
                                                               "lastUserInput": "thanks"})
        self.assertEqual(rc, 0, err)
        text = _doc(out)["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertTrue(text.startswith(LABEL))
        self.assertIn("close-project", text)
        again = self.box.emit("pre_invocation", "agy", {"conversationId": "c1", "invocationNum": 0,
                                                        "lastUserInput": "more"})[1]
        self.assertEqual(_doc(again), {})


class TestRefusalExplanations(GuideBase):
    def test_catalogue_entry_explains_its_kind(self) -> None:
        rc, out, _ = self.box.hook("pre_tool_use", "claude", DENY_CLAUDE)
        self.assertEqual(rc, 2)
        msg = _doc(out)["systemMessage"]
        self.assertIn("Catalogue explanation of protected paths.", msg)
        self.assertIn("refusal.protected-path", msg)
        self.assertLessEqual(len(msg.encode()), 400)

    def test_unknown_kind_gets_the_general_line_naming_hard_stops(self) -> None:
        rc, out, _ = self.box.hook("pre_tool_use", "claude", BASH_DENY_CLAUDE)
        self.assertEqual(rc, 2)
        self.assertIn("[hard_stops]", _doc(out)["systemMessage"])

    def test_a_kind_is_explained_once_per_session(self) -> None:
        first = _doc(self.box.hook("pre_tool_use", "claude", DENY_CLAUDE)[1])
        second = _doc(self.box.hook("pre_tool_use", "claude", DENY_CLAUDE)[1])
        self.assertIn("systemMessage", first)
        self.assertNotIn("systemMessage", second)
        self.assertEqual(first["reason"], second["reason"])

    def test_first_refusal_of_a_kind_is_explained_even_past_the_session_cap(self) -> None:
        box = Box("guided", extra_toml="max_hints_per_session = 1\n")
        self.addCleanup(box.close)
        box.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "itinerary"})
        self.assertIn("systemMessage", _doc(box.hook("pre_tool_use", "claude", DENY_CLAUDE)[1]))

    def test_muted_refusal_is_not_explained(self) -> None:
        self.box.guide("mute", "refusal.protected-path")
        self.assertNotIn("systemMessage", _doc(self.box.hook("pre_tool_use", "claude", DENY_CLAUDE)[1]))


class TestOverlayRefusal(unittest.TestCase):
    """§5: a refusal from a [hooks] pre_tool_use command gets the generic line naming that table."""

    def _box(self, script_body: str) -> Box:
        box = Box("guided")
        self.addCleanup(box.close)
        hook = box.base / "my_gate.py"
        hook.write_text(script_body, encoding="utf-8")
        box.toml.write_text(box.toml.read_text(encoding="utf-8") + f'\n[hooks]\npre_tool_use = ["{hook}"]\n',
                            encoding="utf-8")
        return box

    def test_claude_overlay_block(self) -> None:
        box = self._box('import json\nprint(json.dumps({"decision": "block", "reason": "MINE: no"}))\n'
                        'raise SystemExit(2)\n')
        payload = {"session_id": "s1", "tool_name": "Read", "tool_input": {"file_path": "README.md"}}
        rc, out, _ = box.hook("pre_tool_use", "claude", payload)
        self.assertEqual(rc, 2)
        doc = _doc(out)
        self.assertEqual(doc["reason"], "MINE: no")
        self.assertIn("[hooks] pre_tool_use", doc["systemMessage"])
        self.assertIn("my_gate.py", doc["systemMessage"])

    def test_claude_overlay_plain_text_exit_gets_nothing_added(self) -> None:
        box = self._box('print("plain words")\nraise SystemExit(2)\n')
        payload = {"session_id": "s1", "tool_name": "Read", "tool_input": {"file_path": "README.md"}}
        rc, out, _ = box.hook("pre_tool_use", "claude", payload)
        self.assertEqual((rc, out), (2, "plain words\n"))

    def test_agy_overlay_deny(self) -> None:
        box = self._box('import json\nprint(json.dumps({"decision": "deny", "reason": "MINE: no"}))\n')
        payload = {"conversationId": "c1", "toolCall": {"name": "read_file", "args": {"Path": "README.md"}}}
        doc = _doc(box.hook("pre_tool_use", "agy", payload)[1])
        self.assertEqual(doc["decision"], "deny")
        self.assertTrue(doc["reason"].startswith("MINE: no"))
        self.assertIn(LABEL, doc["reason"])
        self.assertIn("[hooks] pre_tool_use", doc["reason"])


class TestRegistration(unittest.TestCase):
    """§15: emit-guidance entries beside run-hook; PreToolUse keeps its single run-hook entry."""

    def test_claude_settings(self) -> None:
        hooks = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["hooks"]

        def cmds(event: str, matcher: str | None = None) -> list[str]:
            return [h["command"] for g in hooks.get(event, []) if matcher is None or g.get("matcher") == matcher
                    for h in g["hooks"]]

        self.assertTrue(any("emit-guidance.py user_prompt_submit --harness claude" in c
                            for c in cmds("UserPromptSubmit")))
        self.assertTrue(any("emit-guidance.py post_tool_use --harness claude" in c for c in cmds("PostToolUse", "Skill")))
        self.assertTrue(any("emit-guidance.py user_prompt_expansion --harness claude" in c
                            for c in cmds("UserPromptExpansion")))
        pre = cmds("PreToolUse")
        self.assertEqual(len(pre), 1)
        self.assertIn("run-hook.py pre_tool_use", pre[0])

    def test_agy_hooks(self) -> None:
        hooks = json.loads((REPO_ROOT / ".agents" / "hooks.json").read_text(encoding="utf-8"))["hooks"]
        pre_inv = [h["command"] for h in hooks["PreInvocation"]]
        self.assertTrue(any("emit-guidance.py pre_invocation --harness agy" in c for c in pre_inv))
        self.assertLess(next(i for i, c in enumerate(pre_inv) if "run-hook.py" in c),
                        next(i for i, c in enumerate(pre_inv) if "emit-guidance.py" in c))
        pre_tool = [h["command"] for g in hooks["PreToolUse"] for h in g["hooks"]]
        self.assertEqual(len(pre_tool), 1)

    def test_core_toml_ships_standard(self) -> None:
        from lib.config import loads_toml
        g = loads_toml((REPO_ROOT / "2mod1.toml").read_text(encoding="utf-8"))["guidance"]
        self.assertEqual((g["level"], g["help"], g["max_hints_per_turn"], g["max_hints_per_session"]),
                         ("standard", "auto", 2, 12))

    def test_core_catalogue_parses(self) -> None:
        self.assertIsInstance(json.loads((REPO_ROOT / "guidance" / "catalogue.json").read_text(encoding="utf-8")), list)


class TestHeadlessSubcalls(unittest.TestCase):
    """D7: every 2mod1 script that starts a harness sets TWOMOD1_HEADLESS=1 for the child."""

    LAUNCH = re.compile(r"""\[\s*["'](claude|agy)["']\s*,\s*["']-""")  # a harness argv: name, then a flag

    SETS = re.compile(r"""["']TWOMOD1_HEADLESS["']\s*(?:\]\s*=|:)\s*["']1["']""")  # an assignment, not a mention

    @staticmethod
    def _launches(text: str) -> bool:
        """A harness argv anywhere (scripts/ and scripts/lib/): a list or tuple that starts with "claude" or "agy"
        followed by something other than the other harness name (B4: not a literal-pattern grep)."""
        import ast
        for n in ast.walk(ast.parse(text)):
            if isinstance(n, (ast.List, ast.Tuple)) and len(n.elts) >= 2 and isinstance(n.elts[0], ast.Constant) \
                    and n.elts[0].value in ("claude", "agy") \
                    and not (isinstance(n.elts[1], ast.Constant) and n.elts[1].value in ("claude", "agy")):
                return True
        return False

    def test_every_launching_script_sets_the_variable(self) -> None:
        launching = [p for p in sorted((REPO_ROOT / "scripts").rglob("*.py")) if self._launches(p.read_text())]
        self.assertIn("peer-review.py", [p.name for p in launching])
        for p in launching:
            with self.subTest(script=p.name):
                self.assertRegex(p.read_text(), self.SETS)

    def test_peer_review_child_sees_it(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dd = Path(d)
            seen = dd / "seen.txt"
            for name in ("claude", "agy"):  # both faked, so no real harness can be reached
                fake = dd / name
                fake.write_text(f"#!/bin/sh\nprintf '%s' \"$TWOMOD1_HEADLESS\" > '{seen}'\n", encoding="utf-8")
                fake.chmod(fake.stat().st_mode | stat.S_IXUSR)
            overlay = dd / "overlay"
            overlay.mkdir()
            (overlay / "2mod1.overlay.toml").write_text('[workspace]\nmode = "2mod"\n', encoding="utf-8")
            art = dd / "artifact.md"
            art.write_text("# A plan\n\n" + "A sentence with enough words to pass the floor. " * 20, encoding="utf-8")
            from guidance_isolation import isolated_env
            env = isolated_env(dd / "iso", overlay=overlay)
            env["PATH"] = f"{dd}:{env.get('PATH', '')}"
            subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "peer-review.py"), str(art), "--topic", "t",
                            "--direction", "a_to_b"], cwd=str(REPO_ROOT), capture_output=True, text=True, env=env)
            self.assertEqual(seen.read_text(), "1")


class _Tty(io.StringIO):
    def isatty(self) -> bool:
        return True


class TestScriptOffers(GuideBase):
    """§4: a script's follow-up offer goes to stderr, at guided, to a terminal only, once per run."""

    def _offer(self, tty: bool, **env: str) -> str:
        from lib import guidance
        stream = _Tty() if tty else io.StringIO()
        old = dict(os.environ)
        try:
            os.environ.pop("TWOMOD1_HEADLESS", None)  # update() would keep an inherited flag (B1)
            os.environ.update(self.box.env(**env))
            guidance.offer_after_script("open-project", stream=stream)
        finally:
            os.environ.clear()
            os.environ.update(old)
        return stream.getvalue()

    def test_terminal_gets_one_labelled_offer(self) -> None:
        out = self._offer(True)
        self.assertIn("Script follow-up", out)
        self.assertTrue(out.startswith(LABEL))
        self.assertEqual(out.count("mute: `python3 scripts/guide-user.py mute "), 1)

    def test_not_a_terminal_gets_nothing(self) -> None:
        self.assertEqual(self._offer(False), "")

    def test_headless_gets_nothing(self) -> None:
        self.assertEqual(self._offer(True, TWOMOD1_HEADLESS="1"), "")

    def test_standard_gets_nothing(self) -> None:
        box = Box("standard")
        self.addCleanup(box.close)
        self.box = box
        self.assertEqual(self._offer(True), "")

    def test_muted_gets_nothing(self) -> None:
        self.box.guide("mute", "script.open-project")
        self.assertEqual(self._offer(True), "")

    def test_wired_scripts_call_it(self) -> None:
        for name in ("open-project", "close-project", "setup-2mod1", "verify-install", "sync-skills", "peer-review"):
            with self.subTest(script=name):
                text = (REPO_ROOT / "scripts" / f"{name}.py").read_text(encoding="utf-8")
                self.assertIn(f'offer_after_script("{name}")', text)


if __name__ == "__main__":
    unittest.main()
