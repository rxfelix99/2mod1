#!/usr/bin/env python3
# DTG: 202701010110 | STATUS: CURRENT
"""Findings of the live re-test on a fresh VM: the per-session tutor cue (G1), a separator in a read-only chain
(G2), the banned-pattern explanation (G3) and three things the reply checker took for claims (G4)."""
from __future__ import annotations

import json
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from test_guidance_engine import LABEL  # noqa: E402
from test_guidance_tutor import Box, BoxCase  # noqa: E402

QUESTION = "Does 2mod1 work on Windows?"


class TestSessionCue(BoxCase):
    """G1: a guided session that opens with a general question is told to follow the guidance skill."""

    def cues(self, harness: str, text: str, sid: str, box: Box | None = None) -> str:
        box = box or self.box
        if harness == "claude":
            r = box.emit("user_prompt_submit", "claude", {"session_id": sid, "prompt": text})
            doc = json.loads(r.stdout) if r.stdout.strip() else {}
            return doc.get("hookSpecificOutput", {}).get("additionalContext", "")
        r = box.emit("pre_invocation", "agy", {"conversationId": sid, "invocationNum": 0, "lastUserInput": text})
        steps = [s["systemMessage"]["systemMessage"] for s in json.loads(r.stdout).get("injectSteps", [])]
        return "\n".join(s for s in steps if s.startswith("[2mod1 tutor]"))

    def finish_first_session(self, box: Box | None = None) -> None:
        r = (box or self.box).guide("lesson", "mark", "first-session", "done")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_a_general_question_gets_the_rules_once_per_session(self) -> None:
        self.finish_first_session()
        for harness in ("claude", "agy"):
            with self.subTest(harness=harness):
                cue = self.cues(harness, QUESTION, "g1-" + harness)
                for part in ("`guidance` skill", "not covered", "cite", "guidance block"):
                    self.assertIn(part, cue)
                self.assertLessEqual(len(cue.encode()), 300)
                self.assertNotIn("`guidance` skill", self.cues(harness, "How much does it cost?", "g1-" + harness))
                self.assertIn("`guidance` skill", self.cues(harness, QUESTION, "g1-second-" + harness))

    def test_it_comes_beside_a_lesson_cue(self) -> None:
        self.finish_first_session()
        cue = self.cues("claude", "How do I use my overlay?", "g1-both")
        self.assertIn("`guidance` skill", cue)
        self.assertIn("[lesson:overlay-basics]", cue)

    def test_the_first_session_cue_stands_alone_and_the_rules_follow_next_session(self) -> None:
        first = self.cues("claude", "Hi", "g1-first")
        self.assertIn("first-session", first)
        self.assertNotIn("not covered", first)
        self.assertNotIn("not covered", self.cues("claude", QUESTION, "g1-first"))
        self.assertIn("not covered", self.cues("claude", QUESTION, "g1-later"))

    def test_standard_and_headless_get_nothing(self) -> None:
        box = Box("standard")
        self.addCleanup(box.close)
        self.assertEqual(self.cues("claude", QUESTION, "g1-std", box), "")
        self.finish_first_session()
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "g1-hl", "prompt": QUESTION},
                          TWOMOD1_HEADLESS="1")
        self.assertNotIn("tutor", r.stdout)


class TestSeparatorInAReadOnlyChain(unittest.TestCase):
    """G2: `echo ---` between read-only calls is harmless; anything an echo could do beyond printing is not."""
    LIST = "python3 scripts/guide-user.py lesson list"

    def check(self, cmd: str) -> bool:
        from lib.consent import read_only_command
        return read_only_command(cmd)

    def test_plain_echo_passes(self) -> None:
        for sep in ("echo ---", "echo", "echo '--- level'", 'echo "rc=$?"', "echo ok 2>&1"):
            with self.subTest(sep=sep):
                self.assertTrue(self.check(f"{self.LIST}; {sep}; python3 scripts/guide-user.py level"))

    def test_other_echoes_and_commands_still_ask(self) -> None:
        for bad in ("echo x > overlay/WATCH.md", "echo x >> 2mod1.toml", "echo $(id)", "echo `id`", "echo $HOME",
                    "echo *", "echo ~", "echo {a,b}", "echo x | tee f", "echo x & id", "/bin/echo x", "echo 'a\\nb'",
                    "echoo x", "printf x", "cat README.md", "python3 scripts/guide-user.py level off"):
            with self.subTest(bad=bad):
                self.assertFalse(self.check(f"{self.LIST}; {bad}"))

    def test_echo_alone_is_not_a_2mod1_command(self) -> None:
        self.assertFalse(self.check("echo ---"))


class TestBannedPatternExplanation(unittest.TestCase):
    """G3: the explanation names every shipped pattern, so it is true whichever one matched."""

    def test_names_both_shipped_patterns(self) -> None:
        from lib.config import loads_toml
        shipped = loads_toml((REPO_ROOT / "2mod1.toml").read_text(encoding="utf-8"))["hard_stops"]["banned_bash_regex"]
        self.assertEqual(len(shipped), 2, "a new shipped pattern needs its reason in refusal.banned-bash-pattern")
        entry = next(e for e in json.loads((REPO_ROOT / "guidance" / "catalogue.json").read_text(encoding="utf-8"))
                     if e["id"] == "refusal.banned-bash-pattern")
        for part in ("=====", "`.claude`", "`.gemini`"):
            self.assertIn(part, entry["text"])


class TestCheckerArtefacts(unittest.TestCase):
    """G4: a cite in backticks, an evidence tag and a hint copied whole are not claims; an invented hint is."""
    HINT = "Lesson covers this. Read: python3 scripts/guide-user.py lesson show packs\nmute: `python3 scripts/guide-user.py mute lesson.packs`"

    def check(self, text: str, **kw) -> list[str]:
        from lib.config import load_config
        from lib.curriculum import load_curriculum
        from lib.transcript_check import check_reply
        root, cfg, _ = load_config(REPO_ROOT)
        return check_reply(text, load_curriculum(root, cfg), REPO_ROOT, **kw)

    def test_backticked_citation_counts_as_a_citation(self) -> None:
        self.assertEqual(self.check("It reads an `.ics` feed `[lesson:packs]` `[manual:packs/ics-travel/README.md#install]`."),
                         self.check("It reads an `.ics` feed [lesson:packs] [manual:packs/ics-travel/README.md#install]."))
        self.assertTrue(self.check("See `[lesson:nosuch]`."))

    def test_evidence_tags_are_not_claims(self) -> None:
        self.assertEqual(self.check("I could not find it (`[measured]`), so `[inferred]`."), [])
        self.assertTrue(self.check("`[invented]` tag."))

    def test_remember_session_may_always_be_offered(self) -> None:
        self.assertEqual(self.check("You can run `/remember-session` now."), [])
        self.assertTrue(self.check("You can run `/curate-rules` now."))

    def test_a_hint_copied_whole_is_excused_only_if_it_was_given(self) -> None:
        reply = f"Done.\n\n{LABEL} {self.HINT}"
        self.assertEqual(self.check(reply, hints=[f"{LABEL}\n{self.HINT}"]), [])
        self.assertTrue(self.check(reply), "no hint was given")
        self.assertTrue(self.check(f"{LABEL} Run `python3 scripts/evil.py`.", hints=[f"{LABEL} {self.HINT}"]))
        self.assertTrue(self.check(f"{reply}\n\nAlso run `python3 scripts/evil.py`.", hints=[f"{LABEL} {self.HINT}"]))

    def test_cli_takes_the_hints_file(self) -> None:
        import subprocess
        with tempfile.TemporaryDirectory() as tmp:
            (Path(tmp) / "r.txt").write_text(f"Done.\n\n{LABEL} {self.HINT}", encoding="utf-8")
            (Path(tmp) / "h.json").write_text(json.dumps([f"{LABEL} {self.HINT}"]), encoding="utf-8")
            p = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "check-tutor-reply.py"), f"{tmp}/r.txt",
                                "--hints", f"{tmp}/h.json"], capture_output=True, text=True)
            self.assertEqual(p.returncode, 0, p.stdout + p.stderr)


if __name__ == "__main__":
    unittest.main()
