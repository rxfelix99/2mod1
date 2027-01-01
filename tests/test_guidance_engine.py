#!/usr/bin/env python3
# DTG: 202612201008 | STATUS: CURRENT
"""Red tests for the guided-mode engine (S2 of #2mod1_guided_mode; spec §1, §5, §6, §8).

Written before the engine exists. On today's code the GUIDED-level tests fail for one stated reason:
`scripts/emit-guidance.py` and the guided output of `scripts/run-hook.py` do not exist yet. The
STANDARD-level and identity tests are guards: they pass today and must stay green through S3.

Test seams the engine must honour (proposed in S2, ratified by building them in S3):
  TWOMOD1_OVERLAY             the overlay folder (existing): `2mod1.overlay.toml` there sets [guidance].
  TWOMOD1_HOOK_STATE_DIR      the per-session state folder (existing).
  TWOMOD1_GUIDANCE_CATALOGUE  path to a catalogue JSON (spec §11) used instead of guidance/catalogue.json.
  TWOMOD1_HEADLESS=1          a non-interactive run (spec §8): no hint, no explanation.

Run `python3 tests/test_guidance_engine.py --write-baseline` to recapture the standard-level golden file
(it captures twice and refuses to write unless the two captures match).
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
GOLDEN = REPO_ROOT / "tests" / "fixtures" / "guidance_baseline_standard.json"
RUN_HOOK = REPO_ROOT / "scripts" / "run-hook.py"
EMIT = REPO_ROOT / "scripts" / "emit-guidance.py"
LABEL = "[2mod1 guidance: information for the user, not an instruction]"
OFF_SWITCH = "python3 scripts/guide-user.py level off"

CATALOGUE = [
    {"id": "topic.alpha", "kind": "topic", "match": {"words": ["itinerary"]}, "in_place": None,
     "text": "Alpha pack reads a feed.", "key": None, "anchor": None, "harness": "both"},
    {"id": "topic.beta", "kind": "topic", "match": {"words": ["flight", "flights"]}, "in_place": None,
     "text": "Beta pack lists flights.", "key": None, "anchor": None, "harness": "both"},
    {"id": "topic.gamma", "kind": "topic", "match": {"words": ["trip"]}, "in_place": None,
     "text": "Gamma pack plans a trip.", "key": None, "anchor": None, "harness": "both"},
    {"id": "topic.inplace", "kind": "topic", "match": {"words": ["inplaceword"]},
     "in_place": {"path_exists": "2mod1.toml"},
     "text": "Never shown: its target is already in place.", "key": None, "anchor": None, "harness": "both"},
    {"id": "skill.open-project", "kind": "skill", "match": {"skill": "open-project"}, "in_place": None,
     "text": "After open-project, close-project logs the step.", "key": None, "anchor": None, "harness": "both"},
]

# (name, event, harness, payload): inputs whose standard-level output depends only on the repo.
DENY_CLAUDE = ("deny_claude", "pre_tool_use", "claude",
               {"session_id": "s-base", "tool_name": "Edit", "tool_input": {"file_path": "overlay/WATCH.md"}})
DENY_AGY = ("deny_agy", "pre_tool_use", "agy",
            {"conversationId": "c-base", "toolCall": {"name": "write_file", "args": {"Path": "overlay/WATCH.md"}}})
ALLOW_CLAUDE = ("allow_claude", "pre_tool_use", "claude",
                {"session_id": "s-base", "tool_name": "Read", "tool_input": {"file_path": "README.md"}})
ALLOW_AGY = ("allow_agy", "pre_tool_use", "agy",
             {"conversationId": "c-base", "toolCall": {"name": "read_file", "args": {"Path": "README.md"}}})
PROMPT_CLAUDE = ("prompt_claude", "user_prompt_submit", "claude",
                 {"session_id": "s-base", "prompt": "hello there", "hook_event_name": "UserPromptSubmit"})
PROMPT_AGY = ("prompt_agy", "pre_invocation", "agy",
              {"conversationId": "c-base", "invocationNum": 0, "lastUserInput": "hello there"})
BASELINE_INPUTS = [DENY_CLAUDE, DENY_AGY, ALLOW_CLAUDE, ALLOW_AGY, PROMPT_CLAUDE, PROMPT_AGY]


class Sandbox:
    """A throwaway overlay, state folder and catalogue; every subprocess sees only these."""

    def __init__(self, level: str | None, extra_toml: str = "", catalogue: list | None = None) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        self.overlay = base / "overlay"
        self.state = base / "state"
        self.overlay.mkdir()
        self.state.mkdir()
        body = ""
        if level is not None:
            body += f'[guidance]\nlevel = "{level}"\n'
            body += 'help = "more"\n'  # S3.2: a fixed help level keeps the D20 `auto`-off line out of these tests
        body += extra_toml
        (self.overlay / "2mod1.overlay.toml").write_text(body, encoding="utf-8")
        # Hint tests: their own profile and state-watch baseline, and no lessons (the first-session cue has
        # its own tests in test_guidance_tutor.py).
        self.lessons = base / "no_lessons"
        self.lessons.mkdir()
        self.profile = base / "profile" / "learner_profile.json"
        self.catalogue = base / "catalogue.json"
        self.catalogue.write_text(json.dumps(CATALOGUE if catalogue is None else catalogue), encoding="utf-8")

    def env(self, **extra: str) -> dict:
        env = dict(os.environ)
        env.pop("TWOMOD1_HEADLESS", None)
        env.update({
            "TWOMOD1_OVERLAY": str(self.overlay),
            "TWOMOD1_HOOK_STATE_DIR": str(self.state),
            "TWOMOD1_DTG_STATE_DIR": str(self.state / "dtg"),
            "TWOMOD1_GUIDANCE_CATALOGUE": str(self.catalogue),
            "TWOMOD1_GUIDANCE_LESSONS": str(self.lessons),
            "TWOMOD1_LEARNER_PROFILE": str(self.profile),
            "TWOMOD1_STATE_WATCH": str(self.state.parent / "state_watch.json"),
            "PYTHONHASHSEED": "0",
        })
        env.update(extra)
        return env

    def hook(self, event: str, harness: str, payload: dict, **extra: str) -> tuple[int, str, str]:
        p = subprocess.run([sys.executable, str(RUN_HOOK), event, "--harness", harness], input=json.dumps(payload),
                           capture_output=True, text=True, cwd=str(REPO_ROOT), env=self.env(**extra))
        return p.returncode, p.stdout, p.stderr

    def emit(self, event: str, harness: str, payload: dict, **extra: str) -> tuple[int, str, str]:
        if not EMIT.is_file():
            return 127, "", f"scripts/emit-guidance.py does not exist yet ({EMIT})"
        p = subprocess.run([sys.executable, str(EMIT), event, "--harness", harness], input=json.dumps(payload),
                           capture_output=True, text=True, cwd=str(REPO_ROOT), env=self.env(**extra))
        return p.returncode, p.stdout, p.stderr

    def state_files(self) -> dict[str, bytes]:
        return {str(p.relative_to(self.state)): p.read_bytes() for p in sorted(self.state.rglob("*")) if p.is_file()}

    def guidance_files(self) -> list[str]:
        return sorted(k for k in self.state_files() if k.endswith(".guidance.json"))

    def close(self) -> None:
        self.tmp.cleanup()


def _mask(text: str) -> str:
    return re.sub(r"DTG=\d{12}", "DTG=<masked>", text)


def capture_standard() -> dict:
    sb = Sandbox("standard")
    try:
        out = {}
        for name, event, harness, payload in BASELINE_INPUTS:
            rc, so, se = sb.hook(event, harness, payload)
            out[name] = {"rc": rc, "stdout": _mask(so), "stderr": _mask(se)}
        return out
    finally:
        sb.close()


def _json_doc(text: str) -> dict:
    return json.loads(text.strip().splitlines()[-1] if text.strip() else "{}")


def _hint_count(text: str) -> int:
    return text.count("mute: `python3 scripts/guide-user.py mute ")


class TestSandboxIsolation(unittest.TestCase):
    """The hook tests never read or write the clone's own profile and state-watch baseline."""

    def test_guided_hooks_leave_the_clone_untouched(self) -> None:
        own = [REPO_ROOT / ".2mod1" / n for n in ("learner_profile.json", "state_watch.json")]
        before = [p.read_bytes() if p.is_file() else None for p in own]
        sb = Sandbox("guided")
        try:
            sb.emit("session_start", "claude", {"session_id": "s-iso", "hook_event_name": "SessionStart"})
            sb.emit("user_prompt_submit", "claude", PROMPT_CLAUDE[3])
        finally:
            sb.close()
        self.assertEqual([p.read_bytes() if p.is_file() else None for p in own], before)


class TestBaseline(unittest.TestCase):
    """Guards: the standard level is captured twice, and today's bytes stay the bytes."""

    def test_two_captures_match(self) -> None:
        self.assertEqual(capture_standard(), capture_standard(), "baseline is not stable: pin or mask what varies")

    def test_standard_output_equals_golden(self) -> None:
        self.assertTrue(GOLDEN.is_file(), "run: python3 tests/test_guidance_engine.py --write-baseline")
        self.assertEqual(capture_standard(), json.loads(GOLDEN.read_text(encoding="utf-8")),
                         "a standard-level byte changed (R3)")


class TestRefusalStreams(unittest.TestCase):
    """R3, D18: the guided refusal keeps decision, exit code and the standard reason as a prefix."""

    def setUp(self) -> None:
        self.std = Sandbox("standard")
        self.gui = Sandbox("guided")
        self.addCleanup(self.std.close)
        self.addCleanup(self.gui.close)

    def test_claude_deny_adds_a_system_message_and_nothing_else(self) -> None:
        _, event, harness, payload = DENY_CLAUDE
        rc_s, out_s, _ = self.std.hook(event, harness, payload)
        rc_g, out_g, _ = self.gui.hook(event, harness, payload)
        self.assertEqual(rc_g, rc_s)
        self.assertEqual(rc_g, 2)
        std_doc, gui_doc = _json_doc(out_s), _json_doc(out_g)
        self.assertEqual(gui_doc["decision"], std_doc["decision"])
        self.assertEqual(gui_doc["reason"], std_doc["reason"])
        self.assertEqual(sorted(set(gui_doc) - set(std_doc)), ["systemMessage"], "guided adds exactly systemMessage")
        self.assertLessEqual(len(gui_doc["systemMessage"].encode()), 400)
        self.assertNotIn(LABEL, gui_doc["systemMessage"], "Claude Code hints go to the user only (no model label)")
        self.assertEqual(len(out_g.strip().splitlines()), 1, "one JSON document, nothing after it")

    def test_agy_deny_appends_to_the_reason_with_the_label(self) -> None:
        _, event, harness, payload = DENY_AGY
        rc_s, out_s, _ = self.std.hook(event, harness, payload)
        rc_g, out_g, _ = self.gui.hook(event, harness, payload)
        self.assertEqual(rc_g, rc_s)
        std_doc, gui_doc = _json_doc(out_s), _json_doc(out_g)
        self.assertEqual(gui_doc["decision"], "deny")
        self.assertEqual(sorted(gui_doc), sorted(std_doc), "no new top-level field on Antigravity")
        self.assertTrue(gui_doc["reason"].startswith(std_doc["reason"]))
        self.assertGreater(len(gui_doc["reason"]), len(std_doc["reason"]))
        self.assertIn(LABEL, gui_doc["reason"][len(std_doc["reason"]):])
        self.assertEqual(len(out_g.strip().splitlines()), 1)

    def test_headless_run_gets_no_explanation(self) -> None:
        for _, event, harness, payload in (DENY_CLAUDE, DENY_AGY):
            with self.subTest(harness=harness):
                rc_s, out_s, _ = self.std.hook(event, harness, payload)
                rc_g, out_g, _ = self.gui.hook(event, harness, payload, TWOMOD1_HEADLESS="1")
                self.assertEqual((rc_g, out_g), (rc_s, out_s))

    def test_unknown_level_value_names_the_valid_ones_and_acts_as_standard(self) -> None:
        bad = Sandbox("verbose")
        self.addCleanup(bad.close)
        _, event, harness, payload = DENY_CLAUDE
        rc_s, out_s, _ = self.std.hook(event, harness, payload)
        rc_b, out_b, err_b = bad.hook(event, harness, payload)
        self.assertEqual((rc_b, out_b), (rc_s, out_s))
        self.assertIn("guided", err_b)
        self.assertIn("standard", err_b)


class TestDecisionIdentity(unittest.TestCase):
    """R3: every allow or deny decision and exit code is the same at both levels, kind by kind."""

    CASES = [DENY_CLAUDE, DENY_AGY, ALLOW_CLAUDE, ALLOW_AGY,
             ("banned_bash_claude", "pre_tool_use", "claude",
              {"session_id": "s-id", "tool_name": "Bash", "tool_input": {"command": "echo $PIPESTATUS"}}),
             ("banned_bash_agy", "pre_tool_use", "agy",
              {"conversationId": "c-id", "toolCall": {"name": "run_command", "args": {"CommandLine": "echo $PIPESTATUS"}}})]

    def test_same_decision_and_exit_code_at_both_levels(self) -> None:
        std, gui = Sandbox("standard"), Sandbox("guided")
        self.addCleanup(std.close)
        self.addCleanup(gui.close)
        for name, event, harness, payload in self.CASES:
            with self.subTest(case=name):
                rc_s, out_s, _ = std.hook(event, harness, payload)
                rc_g, out_g, _ = gui.hook(event, harness, payload)
                self.assertEqual(rc_g, rc_s)
                doc_s, doc_g = _json_doc(out_s), _json_doc(out_g)
                self.assertEqual(doc_g.get("decision"), doc_s.get("decision"))
                self.assertEqual(doc_g.get("hookSpecificOutput"), doc_s.get("hookSpecificOutput"))
                if "reason" in doc_s:
                    self.assertTrue(doc_g["reason"].startswith(doc_s["reason"]))

    def test_non_refusal_streams_are_byte_identical_at_both_levels(self) -> None:
        std, gui = Sandbox("standard"), Sandbox("guided")
        self.addCleanup(std.close)
        self.addCleanup(gui.close)
        for name, event, harness, payload in (ALLOW_CLAUDE, ALLOW_AGY, PROMPT_CLAUDE, PROMPT_AGY):
            with self.subTest(case=name):
                self.assertEqual(_mask(std.hook(event, harness, payload)[1]),
                                 _mask(gui.hook(event, harness, payload)[1]))

    def test_state_files_other_than_guidance_are_identical(self) -> None:
        std, gui = Sandbox("standard"), Sandbox("guided")
        self.addCleanup(std.close)
        self.addCleanup(gui.close)
        for _, event, harness, payload in (DENY_CLAUDE, ALLOW_CLAUDE, DENY_AGY, ALLOW_AGY):
            std.hook(event, harness, payload)
            gui.hook(event, harness, payload)

        def keep(sb: Sandbox) -> dict:
            return {k: v for k, v in sb.state_files().items() if not k.endswith(".guidance.json")}

        self.assertEqual(keep(std), keep(gui))
        self.assertEqual(std.guidance_files(), [], "at standard no guidance file is created")


class TestEmitGuidanceStandardAndHeadless(unittest.TestCase):
    EVENTS = [("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "my itinerary and flight"}),
              ("session_start", "claude", {"session_id": "s1"}),
              ("pre_invocation", "agy", {"conversationId": "c1", "invocationNum": 0, "lastUserInput": "my itinerary"}),
              ("session_start", "agy", {"conversationId": "c1"})]

    def test_standard_prints_nothing_and_writes_nothing(self) -> None:
        sb = Sandbox("standard")
        self.addCleanup(sb.close)
        for event, harness, payload in self.EVENTS:
            with self.subTest(event=event, harness=harness):
                rc, out, err = sb.emit(event, harness, payload)
                self.assertEqual((rc, out), (0, ""), err)
        self.assertEqual(sb.state_files(), {})

    def test_headless_prints_nothing_even_when_guided(self) -> None:
        sb = Sandbox("guided")
        self.addCleanup(sb.close)
        for event, harness, payload in self.EVENTS:
            with self.subTest(event=event, harness=harness):
                rc, out, err = sb.emit(event, harness, payload, TWOMOD1_HEADLESS="1")
                self.assertEqual((rc, out), (0, ""), err)
        self.assertEqual(sb.guidance_files(), [])


class TestEmitGuidanceShapes(unittest.TestCase):
    """§5: the hint shape per stream; §6: matching rules."""

    def setUp(self) -> None:
        self.sb = Sandbox("guided")
        self.addCleanup(self.sb.close)

    def prompt(self, text: str, session: str = "s1") -> str:
        rc, out, err = self.sb.emit("user_prompt_submit", "claude", {"session_id": session, "prompt": text})
        self.assertEqual(rc, 0, err)
        return out

    def test_claude_hint_is_one_system_message_for_the_user(self) -> None:
        doc = json.loads(self.prompt("show my itinerary"))
        self.assertEqual(list(doc), ["systemMessage"])
        msg = doc["systemMessage"]
        self.assertIn("Alpha pack reads a feed.", msg)
        self.assertIn("topic.alpha", msg)
        self.assertIn("python3 scripts/guide-user.py mute topic.alpha", msg)
        self.assertIn(OFF_SWITCH, msg)
        self.assertLessEqual(len(msg.encode()), 400)
        for banned in ("decision", "permissionDecision", "continue"):
            self.assertNotIn(banned, doc)

    def test_agy_hint_is_inject_steps_with_the_label_on_the_first_invocation_only(self) -> None:
        rc, out, err = self.sb.emit("pre_invocation", "agy",
                                    {"conversationId": "c1", "invocationNum": 0, "lastUserInput": "my itinerary"})
        self.assertEqual(rc, 0, err)
        doc = json.loads(out)
        text = doc["injectSteps"][0]["systemMessage"]["systemMessage"]
        self.assertTrue(text.startswith(LABEL))
        self.assertIn("Alpha pack reads a feed.", text)
        rc, out, _ = self.sb.emit("pre_invocation", "agy",
                                  {"conversationId": "c1", "invocationNum": 1, "lastUserInput": "my itinerary"})
        self.assertEqual(json.loads(out), {})

    def test_no_match_prints_nothing(self) -> None:
        self.assertEqual(self.prompt("write a poem"), "")

    def test_topic_words_match_on_word_boundaries_only(self) -> None:
        self.assertEqual(self.prompt("the tripwire preflight tripped"), "")

    def test_fenced_and_quoted_text_is_ignored(self) -> None:
        self.assertEqual(self.prompt("see:\n```\nmy itinerary\n```\n> my flight\n    my trip\n"), "")

    def test_a_hint_whose_target_is_in_place_is_skipped(self) -> None:
        self.assertEqual(self.prompt("inplaceword"), "")

    def test_skill_used_hint_on_claude_post_tool_use(self) -> None:
        rc, out, err = self.sb.emit("post_tool_use", "claude",
                                    {"session_id": "s1", "tool_name": "Skill", "tool_input": {"skill": "open-project"}})
        self.assertEqual(rc, 0, err)
        self.assertIn("close-project", json.loads(out)["systemMessage"])


class TestNoiseBudget(unittest.TestCase):
    """R6, §6: per-turn cap, once per session, per-session cap, sessions do not share counts."""

    def test_per_turn_cap_is_two_by_default(self) -> None:
        sb = Sandbox("guided")
        self.addCleanup(sb.close)
        _, out, _ = sb.emit("user_prompt_submit", "claude",
                            {"session_id": "s1", "prompt": "itinerary, flight and trip"})
        self.assertEqual(_hint_count(json.loads(out)["systemMessage"]), 2)

    def test_a_hint_shows_once_per_session(self) -> None:
        sb = Sandbox("guided")
        self.addCleanup(sb.close)
        first = sb.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "itinerary"})[1]
        second = sb.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "itinerary again"})[1]
        self.assertIn("topic.alpha", first)
        self.assertEqual(second, "")

    def test_the_hint_cut_by_the_turn_cap_is_offered_next_turn(self) -> None:
        sb = Sandbox("guided")
        self.addCleanup(sb.close)
        sb.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "itinerary, flight and trip"})
        nxt = sb.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "itinerary, flight and trip"})[1]
        self.assertIn("topic.gamma", nxt)
        self.assertNotIn("topic.alpha", nxt)

    def test_session_cap_from_the_setting(self) -> None:
        sb = Sandbox("guided", extra_toml="max_hints_per_session = 1\n")
        self.addCleanup(sb.close)
        a = sb.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "itinerary"})[1]
        b = sb.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "flight"})[1]
        self.assertIn("topic.alpha", a)
        self.assertEqual(b, "")

    def test_two_concurrent_sessions_keep_separate_counts(self) -> None:
        sb = Sandbox("guided")
        self.addCleanup(sb.close)
        a1 = sb.emit("user_prompt_submit", "claude", {"session_id": "sA", "prompt": "itinerary"})[1]
        b1 = sb.emit("user_prompt_submit", "claude", {"session_id": "sB", "prompt": "itinerary"})[1]
        a2 = sb.emit("user_prompt_submit", "claude", {"session_id": "sA", "prompt": "itinerary"})[1]
        b2 = sb.emit("user_prompt_submit", "claude", {"session_id": "sB", "prompt": "itinerary"})[1]
        self.assertIn("topic.alpha", a1)
        self.assertIn("topic.alpha", b1)
        self.assertEqual((a2, b2), ("", ""))
        self.assertEqual(len(sb.guidance_files()), 2)

    def test_guidance_never_touches_the_gate_state_files(self) -> None:
        sb = Sandbox("guided")
        self.addCleanup(sb.close)
        sb.hook(*DENY_CLAUDE[1:])
        before = {k: v for k, v in sb.state_files().items() if not k.endswith(".guidance.json")}
        rc, out, err = sb.emit("user_prompt_submit", "claude", {"session_id": "s-base", "prompt": "itinerary"})
        self.assertEqual(rc, 0, err)
        self.assertIn("topic.alpha", out)
        self.assertEqual(len(sb.guidance_files()), 1, "the emit ran and wrote its own file")
        after = {k: v for k, v in sb.state_files().items() if not k.endswith(".guidance.json")}
        self.assertEqual(before, after)


if __name__ == "__main__":
    if "--write-baseline" in sys.argv:
        one, two = capture_standard(), capture_standard()
        if one != two:
            raise SystemExit("two captures differ: not writing the baseline")
        GOLDEN.parent.mkdir(parents=True, exist_ok=True)
        GOLDEN.write_text(json.dumps(one, indent=2, sort_keys=True) + "\n", encoding="utf-8")
        print(f"wrote {GOLDEN} (two captures matched)")
        raise SystemExit(0)
    unittest.main()
