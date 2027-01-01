#!/usr/bin/env python3
# DTG: 202701010145 | STATUS: CURRENT
"""S4.1 of #2mod1_guided_mode: the lesson lint (spec §9, §14, R2, R11) and the shipped curriculum.

Written red first. The lint lives in `scripts/lib/catalogue_lint.py`:
  lint_lessons(root, folder, exempt, coverage=True) -> findings, each "<CODE> <lesson id or item>: <detail>"
  volume_i_sections(root) -> every `##` section anchor of Volume I (docs/operations/0*.md)

One direction: every anchor, script, flag, skill, setting key and placeholder a lesson names exists; every
command a lesson's text shows matches one of its command templates; every check runs one known script; every
section fits its byte limit; every lesson is reachable from first-session. The other direction: every Volume I
section is taught by a lesson or sits in guidance/exempt.json `volume_i` with a reason.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

LESSONS_DIR = REPO_ROOT / "guidance" / "lessons"
EXEMPT_FILE = REPO_ROOT / "guidance" / "exempt.json"
ADVICE_FILE = REPO_ROOT / "guidance" / "model_advice.json"
# The SBS list for S4.1: first session, overlay and the rest of setup, mode choice, memory and its caps, projects,
# watch relief, peer review, packs, customization through the overlay.
REQUIRED = {"first-session", "verify-setup", "overlay-basics", "modes", "model-effort", "memory", "projects",
            "watch-relief", "peer-review", "packs", "customize"}


def lint_mod():
    from lib import catalogue_lint
    return catalogue_lint


def lesson_text(lid="first-session", **over):
    head = {"id": lid, "title": "A lesson", "order": "10", "core": "yes", "requires": "",
            "topics": "hello", "objective": "The user can do a thing.",
            "anchors": "docs/operations/02_installation_and_setup.md#24-verification-of-sentinels-and-byte-caps",
            "check": "python3 scripts/verify-install.py", "done_when": "the check exits 0",
            "commands": "python3 scripts/verify-install.py; python3 scripts/guide-user.py lesson show {id}"}
    sections = {"more": "Run `python3 scripts/verify-install.py`, {exec_b_short_name}.",
                "some": "Run `python3 scripts/verify-install.py`.", "less": "`python3 scripts/verify-install.py`"}
    for k, v in over.items():
        if k in sections:
            sections[k] = v
        else:
            head[k] = v
    lines = [f"<!-- lesson: {lid} -->"] + [f"{k}: {v}" for k, v in head.items() if v is not None]
    for s in ("more", "some", "less"):
        lines += ["", f"## {s}", sections[s]]
    return "\n".join(lines) + "\n"


def codes(findings, ident=None):
    out = set()
    for f in findings:
        code, _, rest = f.partition(" ")
        if ident is None or rest.startswith(ident + ":"):
            out.add(code)
    return out


class Box:
    """A temporary lessons folder."""

    def __init__(self, files: dict[str, str]):
        self.dir = Path(tempfile.mkdtemp(prefix="lessons_"))
        for lid, text in files.items():
            (self.dir / f"{lid}.md").write_text(text, encoding="utf-8")

    def lint(self, exempt=None, coverage=False):
        return lint_mod().lint_lessons(REPO_ROOT, self.dir, exempt or {}, coverage=coverage)

    def close(self):
        shutil.rmtree(self.dir, ignore_errors=True)


class TestCensus(unittest.TestCase):
    def test_volume_i_sections(self) -> None:
        found = lint_mod().volume_i_sections(REPO_ROOT)
        heads = 0
        for f in sorted((REPO_ROOT / "docs" / "operations").glob("0*.md")):
            heads += len(re.findall(r"^## ", f.read_text(encoding="utf-8"), re.M))
        self.assertEqual(len(found), heads)
        self.assertGreaterEqual(heads, 30)
        self.assertIn("docs/operations/04_walkthroughs_uc1_to_uc7.md#uc5--read-only-executive-peer-review", found)
        for a in found:
            self.assertIsNotNone(lint_mod().anchor_section(REPO_ROOT, a), a)


class TestOneDirection(unittest.TestCase):
    def run_one(self, **over):
        box = Box({"first-session": lesson_text(**over)})
        try:
            return box.lint()
        finally:
            box.close()

    def test_good_lesson_is_clean(self) -> None:
        self.assertEqual(self.run_one(), [])

    def test_parse_error(self) -> None:
        self.assertIn("LESSON_PARSE", codes(self.run_one(objective=None)))

    def test_bad_anchor(self) -> None:
        self.assertIn("BAD_ANCHOR", codes(self.run_one(anchors="docs/operations/02_installation_and_setup.md#nope")))
        self.assertIn("BAD_ANCHOR", codes(self.run_one(anchors="docs/nothing.md")))

    def test_unknown_script_in_command_and_text(self) -> None:
        self.assertIn("UNKNOWN_SCRIPT", codes(self.run_one(commands="python3 scripts/no-such.py")))
        self.assertIn("UNKNOWN_SCRIPT", codes(self.run_one(more="Run `no-such.py`.")))

    def test_unknown_flag(self) -> None:
        self.assertIn("UNKNOWN_FLAG", codes(self.run_one(commands="python3 scripts/verify-install.py --nope")))

    def test_unknown_skill(self) -> None:
        self.assertIn("UNKNOWN_SKILL", codes(self.run_one(commands="/no-such-skill")))
        self.assertIn("UNKNOWN_SKILL", codes(self.run_one(more="Run `/no-such-skill` now.")))
        self.assertEqual(self.run_one(more="Run `/open-project` or `/model sonnet`.",
                                      commands="python3 scripts/verify-install.py; /open-project; /model {model}"), [])

    def test_unknown_key(self) -> None:
        self.assertIn("UNKNOWN_KEY", codes(self.run_one(more="Set `[guidance] nope`.")))

    def test_unknown_placeholder(self) -> None:
        self.assertIn("UNKNOWN_PLACEHOLDER", codes(self.run_one(less="Hi {nobody}.")))

    def test_text_command_must_match_a_template(self) -> None:
        self.assertIn("CMD_NOT_TEMPLATE", codes(self.run_one(more="Run `python3 scripts/guide-user.py level off`.")))
        self.assertEqual(self.run_one(more="Run `python3 scripts/guide-user.py lesson show modes`."), [])

    def test_bad_check(self) -> None:
        self.assertIn("BAD_CHECK", codes(self.run_one(check="python3 scripts/no-such.py")))
        self.assertIn("BAD_CHECK", codes(self.run_one(check="python3 scripts/verify-install.py && true")))

    def test_no_check_needs_a_mark(self) -> None:
        self.assertIn("NO_CHECK", codes(self.run_one(check="", done_when="the user knows")))
        self.assertEqual(self.run_one(check="", done_when="the user marks it with lesson mark"), [])

    def test_section_limits(self) -> None:
        self.assertIn("TOO_LONG", codes(self.run_one(less="x" * 801)))
        self.assertIn("TOO_LONG", codes(self.run_one(some="x" * 1601)))
        self.assertIn("TOO_LONG", codes(self.run_one(more="x" * 3001)))

    def test_reachability(self) -> None:
        box = Box({"first-session": lesson_text(), "island": lesson_text("island", order="20")})
        try:
            self.assertIn("NOT_REACHABLE", codes(box.lint(), "island"))
        finally:
            box.close()
        box = Box({"other": lesson_text("other")})
        try:
            self.assertIn("NO_FIRST_LESSON", codes(box.lint()))
        finally:
            box.close()


class TestOtherDirection(unittest.TestCase):
    def test_uncovered_and_exempt_sections(self) -> None:
        box = Box({"first-session": lesson_text()})
        try:
            out = box.lint(coverage=True)
            self.assertIn("UNCOVERED_SECTION", codes(out))
            self.assertNotIn("docs/operations/02_installation_and_setup.md#24-verification-of-sentinels-and-byte-caps",
                             " ".join(out))
            a = "docs/operations/02_installation_and_setup.md#21-prerequisites-on-a-standard-mac"
            self.assertNotIn(a, " ".join(box.lint({"volume_i": {a: "a reason"}}, coverage=True)))
            self.assertIn("STALE_EXEMPTION", codes(box.lint({"volume_i": {"docs/x.md#y": "r"}})))
            self.assertIn("BAD_EXEMPTION", codes(box.lint({"volume_i": {a: ""}})))
        finally:
            box.close()

    def test_subsection_anchor_covers_its_section(self) -> None:
        box = Box({"first-session": lesson_text(
            anchors="docs/operations/05_getting_to_know_2mod1.md#stage-2--law-rationale-and-shared-memory-rules")})
        try:
            self.assertNotIn("#51-six-stage-self-interrogation-playbook", " ".join(box.lint(coverage=True)))
        finally:
            box.close()


class TestShippedCurriculum(unittest.TestCase):
    def setUp(self) -> None:
        from lib import curriculum
        self.cur = curriculum
        self.exempt = json.loads(EXEMPT_FILE.read_text(encoding="utf-8"))
        self.lessons = curriculum.load_curriculum(REPO_ROOT, {"workspace": {"overlay_root": "/nonexistent-overlay"}})

    def test_lints_clean(self) -> None:
        self.assertEqual(lint_mod().lint_lessons(REPO_ROOT, LESSONS_DIR, self.exempt, coverage=True), [])

    def test_catalogue_still_lints_clean_with_the_new_exemptions(self) -> None:
        cat = json.loads((REPO_ROOT / "guidance" / "catalogue.json").read_text(encoding="utf-8"))
        self.assertEqual(lint_mod().lint(REPO_ROOT, cat, self.exempt, coverage=True), [])

    def test_required_lessons_present(self) -> None:
        self.assertLessEqual(REQUIRED, {x["id"] for x in self.lessons})

    def test_first_lesson_is_first_session(self) -> None:
        self.assertEqual(self.lessons[0]["id"], "first-session")
        self.assertEqual(self.lessons[0]["requires"], [])

    def test_a_novice_reaches_every_lesson(self) -> None:
        prof = self.cur.migrate_profile({}, self.lessons)
        seen = []
        while True:
            nxt = self.cur.next_lesson(self.lessons, prof)
            if nxt is None:
                break
            seen.append(nxt["id"])
            prof["lessons"][nxt["id"]] = {"state": "done"}
        self.assertEqual(sorted(seen), sorted(x["id"] for x in self.lessons))
        self.assertEqual(seen[0], "first-session")

    def test_each_lesson_names_objective_anchor_and_done_when(self) -> None:
        self.assertGreaterEqual(len(self.lessons), len(REQUIRED))
        for x in self.lessons:
            self.assertTrue(x["objective"] and x["anchors"] and x["done_when"], x["id"])
            self.assertTrue(x["check"] or "lesson mark" in x["done_when"], x["id"])

    def test_topic_words_pull_the_right_lesson(self) -> None:
        prof = self.cur.migrate_profile({}, self.lessons)
        for prompt, lid in (("how does watch relief work?", "watch-relief"),
                            ("can I get a second opinion from the other model?", "peer-review"),
                            ("what add-on packs are there?", "packs")):
            chain = self.cur.pull_forward(self.lessons, prof, prompt)
            self.assertTrue(chain, prompt)
            self.assertEqual(chain[-1]["id"], lid, prompt)

    def test_first_session_matches_the_target_conversation(self) -> None:
        fs = self.cur.find(self.lessons, "first-session")
        more = fs["sections"]["more"]
        for needle in ("{exec_b_name}", "{exec_b_short_name}", "name set {name}", "name decline", "modes"):
            self.assertIn(needle, more + " ".join(fs["commands"]), needle)


class TestModelAdvice(unittest.TestCase):
    def test_confirmed_and_trial_safe(self) -> None:
        from lib import curriculum
        data = json.loads(ADVICE_FILE.read_text(encoding="utf-8"))
        loaded = curriculum.load_model_advice(ADVICE_FILE)  # the shipped file passes the loader's schema (B5)
        self.assertTrue(loaded["activities"])
        self.assertTrue(data["activities"])
        self.assertNotIn("unconfirmed", json.dumps(data))
        self.assertIn("_confirmed", data)
        # Every Antigravity plan includes Helium; Neon and Carbon need a paid Google AI Pro plan, an eligible device
        # trial or Ultra (antigravity.google/docs/models), so no row may send a reader to one of them.
        for act, per in data["activities"].items():
            self.assertEqual({p["model"] for p in per["agy"]}, {"gemini-helium"}, act)

    def test_advice_and_lessons_follow_the_configured_models(self) -> None:
        from lib.config import loads_toml
        agents = loads_toml((REPO_ROOT / "2mod1.toml").read_text(encoding="utf-8"))["agents"]
        plan = json.loads(ADVICE_FILE.read_text(encoding="utf-8"))["activities"]["plan"]["agy"][0]
        self.assertEqual((plan["model"], plan["effort"]),
                         (agents["exec_a_default_model"], agents["exec_a_default_effort"]))
        lessons = REPO_ROOT / "guidance" / "lessons"
        review = (lessons / "peer-review.md").read_text(encoding="utf-8")
        named = set(re.findall(r"`(gemini-[a-z0-9-]+)`", review))
        self.assertEqual(named, {agents["exec_a_peer_review_model"]})
        topics = next(x for x in (lessons / "model-effort.md").read_text(encoding="utf-8").splitlines()
                      if x.startswith("topics:"))
        self.assertIn("helium", topics)


if __name__ == "__main__":
    unittest.main()
