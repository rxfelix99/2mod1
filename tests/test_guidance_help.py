#!/usr/bin/env python3
# DTG: 202612211849 | STATUS: CURRENT
"""S3.2 tests for guided mode's help-level estimator (#2mod1_guided_mode spec §10; R12, D10, D11, D20).

The scorer places the tuning sessions at their labels; one odd prompt does not move the band; four
consistent expert prompts reach `less`; neutral prompts change nothing; the floor holds `some` while a core
lesson is open; falls are proposed and rises applied, each in one line; the user's words and the setting
outrank the estimate; `help auto` hands the level back to the estimate; with `auto` off (D20) the level is
`more` and says so once; the profile never holds prompt text.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
FIXTURES = REPO_ROOT / "tests" / "fixtures"
TUNING = FIXTURES / "guidance_help_tuning.json"
LESSONS = FIXTURES / "guidance_lessons"
EMIT = REPO_ROOT / "scripts" / "emit-guidance.py"
GUIDE = REPO_ROOT / "scripts" / "guide-user.py"

EXPERT = "watch.py --status says none after relief"      # a script and a flag: an expert signal
EXPERT2 = "does protected_paths in [hard_stops] extend the core list?"
NOVICE = "what is a hook? I don't understand"
NEUTRAL = "ok thanks"
ONE_EXPERT = "i-relieve-you sets it then"                 # a skill name only: one expert point


def est():
    from lib import estimator
    return estimator


def vocab():
    """The core config only: an empty overlay, so a clone's own overlay cannot change the vocabulary (B1)."""
    from lib.config import load_config
    with tempfile.TemporaryDirectory() as empty:
        old = os.environ.get("TWOMOD1_OVERLAY")
        os.environ["TWOMOD1_OVERLAY"] = empty
        try:
            root, cfg, _ = load_config(REPO_ROOT)
            return est().Vocab.from_repo(root, cfg)
        finally:
            if old is None:
                os.environ.pop("TWOMOD1_OVERLAY", None)
            else:
                os.environ["TWOMOD1_OVERLAY"] = old


def lessons(core_done: bool = False) -> tuple[list, dict]:
    from lib import curriculum, guidance
    les = [{"id": "a", "core": True, "requires": []}, {"id": "b", "core": True, "requires": ["a"]},
           {"id": "c", "core": False, "requires": []}]
    prof = guidance.new_profile()
    if core_done:
        prof["lessons"] = {"a": {"state": "done"}, "b": {"state": "known"}}
    return les, prof


AUTO = {"guidance": {"level": "guided", "help": "auto"}}


class TestScorer(unittest.TestCase):
    def test_tuning_sessions_land_on_their_labels(self):
        data = json.loads(TUNING.read_text(encoding="utf-8"))["sessions"]
        v = vocab()
        placed = [(s["id"], s["label"], est().estimate(s["turns"], v)) for s in data]
        wrong = [p for p in placed if p[1] != p[2]]
        # Tuned at 27 of 30 (S3.2); a scorer change that loses any of them, or puts a `more` user at `less`, fails.
        self.assertLessEqual(len(wrong), 3, wrong)
        self.assertEqual([p for p in wrong if p[1] == "more" and p[2] == "less"], [])

    def test_signals(self):
        v = vocab()
        self.assertGreater(est().prompt_score(NOVICE, v), 0)
        self.assertLess(est().prompt_score(EXPERT, v), 0)
        self.assertLess(est().prompt_score(EXPERT2, v), 0)
        self.assertEqual(est().prompt_score(NEUTRAL, v), 0)
        self.assertEqual(est().prompt_score("what is this? how do I start? explain please, I'm new", v), 2)
        self.assertEqual(est().prompt_score("watch.py --status and setup-2mod1.py --mode 2mod in [workspace]", v), -2)

    def test_plain_words_that_are_also_key_names_do_not_count(self):
        v = vocab()
        for text in ("what mode should I pick", "can you check my name is right", "I need more help"):
            self.assertGreaterEqual(est().prompt_score(text, v), 0, text)
        self.assertEqual(est().prompt_score("does it keep my notes?", v), -0.5)   # a plain question

    def test_paste_counts_before_block_removal_and_quoted_words_after(self):
        v = vocab()
        trace = "help:\n```\nTraceback (most recent call last):\n  File \"x.py\", line 1\nValueError: bad\n```"
        self.assertLess(est().prompt_score(trace, v), 0)
        quoted = "```\nwhat is a hook? how do I explain this\n```"
        self.assertLessEqual(est().prompt_score(quoted, v), 0)

    def test_four_expert_prompts_reach_less(self):
        v = vocab()
        self.assertEqual(est().prompt_score(ONE_EXPERT, v), -1)
        self.assertEqual(est().estimate([ONE_EXPERT], v), "more")       # one prompt never moves the band
        self.assertEqual(est().estimate([ONE_EXPERT] * 4, v), "less")   # spec §10: within four

    def test_one_odd_prompt_does_not_move_the_band(self):
        v = vocab()
        self.assertEqual(est().estimate([NOVICE, NOVICE, EXPERT, NOVICE], v), "more")
        self.assertEqual(est().estimate([EXPERT] * 5 + [NOVICE], v), "less")

    def test_neutral_prompts_change_nothing(self):
        state = est().new_state()
        after = est().step(dict(state), 0)
        self.assertEqual(after, state)
        self.assertEqual(est().estimate([NEUTRAL] * 8, vocab()), "more")

    def test_score_is_clipped_and_starts_more(self):
        state = est().new_state()
        self.assertEqual(state["band"], "more")
        for _ in range(20):
            state = est().step(state, -5)
        self.assertGreaterEqual(state["score"], -2.0)


class TestPolicy(unittest.TestCase):
    def test_rise_is_applied_with_one_undo_line(self):
        les, prof = lessons()
        prof["help"].update({"level": "some", "band": "some", "score": 0.0})
        lines = []
        for _ in range(4):
            lines += est().observe(prof, NOVICE, AUTO, les, vocab(), accepted=True)
        self.assertEqual(prof["help"]["level"], "more")
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("help some", lines[0])

    def test_fall_is_proposed_once_and_not_applied(self):
        les, prof = lessons(core_done=True)
        lines = []
        for _ in range(6):
            lines += est().observe(prof, EXPERT, AUTO, les, vocab(), accepted=True)
        self.assertEqual(prof["help"]["level"], "more")
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("less help", lines[0])
        self.assertIn("help less", lines[0])

    def test_floor_holds_some_while_a_core_lesson_is_open(self):
        les, prof = lessons(core_done=False)
        lines = []
        for _ in range(6):
            lines += est().observe(prof, EXPERT, AUTO, les, vocab(), accepted=True)
        self.assertEqual(prof["help"]["band"], "less")       # the estimate itself is not floored
        self.assertTrue(lines and all("help some" in ln and "help less" not in ln for ln in lines), lines)

    def test_user_words_outrank_the_estimate(self):
        les, prof = lessons()
        lines = est().observe(prof, "less help please", AUTO, les, vocab(), accepted=True)
        self.assertEqual((prof["help"]["level"], prof["help"]["source"]), ("less", "user"))
        self.assertEqual(len(lines), 1)
        for _ in range(4):
            self.assertEqual(est().observe(prof, NOVICE, AUTO, les, vocab(), accepted=True), [])
        self.assertEqual(prof["help"]["level"], "less")
        est().observe(prof, "can you explain more", AUTO, les, vocab(), accepted=True)
        self.assertEqual(prof["help"]["level"], "more")

    def test_quoted_user_words_do_not_count(self):
        les, prof = lessons()
        est().observe(prof, "> less help\nwhy did it say that?", AUTO, les, vocab(), accepted=True)
        self.assertEqual(prof["help"]["source"], "auto")

    def test_setting_outranks_everything(self):
        from lib import curriculum
        les, prof = lessons()
        cfg = {"guidance": {"level": "guided", "help": "some"}}
        self.assertEqual(est().observe(prof, "less help", cfg, les, vocab(), accepted=True), [])
        self.assertEqual(curriculum.help_level(cfg, prof), "some")

    def test_auto_off_behaves_as_more_and_says_so_once(self):
        les, prof = lessons(core_done=True)
        prof["help"].update({"level": "less", "band": "less"})
        from lib import curriculum
        # Once per install (S6.1): the flag is kept in the profile, so later sessions stay quiet.
        lines = est().observe(prof, EXPERT, AUTO, les, vocab(), accepted=False)
        lines += est().observe(prof, EXPERT, AUTO, les, vocab(), accepted=False)
        lines += est().observe(prof, EXPERT, AUTO, les, vocab(), accepted=False)
        self.assertEqual(len(lines), 1, lines)
        self.assertIn("help", lines[0])
        self.assertEqual(curriculum.help_level(AUTO, prof, accepted=False), "more")


class Box:
    def __init__(self) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        base = Path(self.tmp.name)
        (base / "overlay").mkdir()
        (base / "state").mkdir()
        (base / "overlay" / "2mod1.overlay.toml").write_text('[guidance]\nlevel = "guided"\n', encoding="utf-8")
        (base / "catalogue.json").write_text("[]", encoding="utf-8")
        self.base = base
        self.profile = base / "dot2mod1" / "learner_profile.json"

    def env(self) -> dict:
        env = dict(os.environ)
        env.pop("TWOMOD1_HEADLESS", None)
        env.update({"TWOMOD1_OVERLAY": str(self.base / "overlay"), "TWOMOD1_HOOK_STATE_DIR": str(self.base / "state"),
                    "TWOMOD1_DTG_STATE_DIR": str(self.base / "state" / "dtg"),
                    "TWOMOD1_GUIDANCE_CATALOGUE": str(self.base / "catalogue.json"),
                    "TWOMOD1_LEARNER_PROFILE": str(self.profile),
                    "TWOMOD1_STATE_WATCH": str(self.base / "dot2mod1" / "state_watch.json"),
                    "TWOMOD1_GUIDANCE_LESSONS": str(LESSONS), "PYTHONHASHSEED": "0"})
        return env

    def prompt(self, text: str, sid: str = "s1") -> dict:
        r = subprocess.run([sys.executable, str(EMIT), "user_prompt_submit", "--harness", "claude"],
                           input=json.dumps({"session_id": sid, "prompt": text}), capture_output=True, text=True,
                           env=self.env(), cwd=str(REPO_ROOT), timeout=60)
        return json.loads(r.stdout) if r.stdout.strip() else {}


class TestShippedOff(unittest.TestCase):
    """D20: the held-out floor was missed (S3.2), so this version ships with `auto` acting as `more`."""

    def test_shipped_switch_is_off_and_auto_means_more(self):
        from lib import curriculum, guidance
        self.assertFalse(guidance.HELP_AUTO_ACCEPTED)
        les, prof = lessons(core_done=True)
        prof["help"].update({"level": "less", "band": "less"})
        self.assertEqual(curriculum.help_level(AUTO, prof), "more")

    def test_counts_signals_without_prompt_text_when_on(self):
        les, prof = lessons()
        secret = "zanzibarquokka"
        for text in (f"what is a {secret}? I don't understand", f"watch.py --status {secret}", NEUTRAL):
            est().observe(prof, text, AUTO, les, vocab(), accepted=True)
        self.assertNotIn(secret, json.dumps(prof))
        sig = prof["signals"]
        self.assertEqual((sig["novice"], sig["expert"], sig["neutral"]), (1, 1, 1))


class TestThroughTheHook(unittest.TestCase):
    def test_off_says_so_once_scores_nothing_and_holds_no_prompt_text(self):
        box = Box()
        secret = "zanzibarquokka"
        docs = [box.prompt(text) for text in (f"what is a {secret}? I don't understand",
                                              f"watch.py --status {secret}", NEUTRAL)]
        said = [d.get("systemMessage", "") for d in docs if "not estimating" in d.get("systemMessage", "")]
        self.assertEqual(len(said), 1, docs)
        raw = box.profile.read_text(encoding="utf-8")
        self.assertNotIn(secret, raw)
        prof = json.loads(raw)
        self.assertEqual(prof["signals"], {"novice": 0, "expert": 0, "neutral": 0})
        self.assertEqual(prof["help"]["score"], 1.0)

    def test_user_words_line_reaches_the_user_channel(self):
        box = Box()
        box.prompt("hello")  # the first-session cue takes the first prompt
        doc = box.prompt("less help please")
        self.assertIn("help", doc.get("systemMessage", ""))
        self.assertEqual(json.loads(box.profile.read_text(encoding="utf-8"))["help"]["level"], "less")

    def test_help_auto_hands_the_level_back(self):
        box = Box()
        box.prompt("hello")
        box.prompt("less help")
        self.assertEqual(json.loads(box.profile.read_text(encoding="utf-8"))["help"]["source"], "user")
        r = subprocess.run([sys.executable, str(GUIDE), "help", "auto"], capture_output=True, text=True,
                           env=box.env(), cwd=str(REPO_ROOT), timeout=60)
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(json.loads(box.profile.read_text(encoding="utf-8"))["help"]["source"], "auto")


if __name__ == "__main__":
    unittest.main()
