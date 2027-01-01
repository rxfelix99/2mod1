#!/usr/bin/env python3
# DTG: 202612181825 | STATUS: CURRENT
"""S4 of #2mod1_guided_mode: the two-way catalogue lint (spec §11, §14) and the shipped catalogue.

Written red first. The lint lives in `scripts/lib/catalogue_lint.py`:
  lint(root, catalogue, exempt) -> list of findings, each "<CODE> <id or item>: <detail>"
  refusal_kinds(root) -> the refusal kinds the hard-stop sources can emit, read from their code
  anchor_section(root, anchor) -> the Markdown section an anchor names, or None

The bad-input tests feed one fault each and assert its code, so a lint that passes everything fails here.
"""
from __future__ import annotations

import json
import sys
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

CATALOGUE_FILE = REPO_ROOT / "guidance" / "catalogue.json"
EXEMPT_FILE = REPO_ROOT / "guidance" / "exempt.json"

# Every kind check-hard-stops.py, check-dtg-stamps.py and the hook libraries can emit today (read 202612181819).
KNOWN_KINDS = {
    "BANNED_BASH_PATTERN", "SSH_OSASCRIPT_DENIED", "BACKTICK_HEREDOC", "BACKTICK_PYTHON_C", "ZSH_PIPESTATUS",
    "ZSH_VARIABLE_COMMAND", "UNBOUNDED_SEARCH_DENIED", "PROTECTED_READ_PATH_DENIED", "PROTECTED_PATH_DENIED",
    "BANNED_MCP_ARG", "FUTURE_DTG_DENIED", "UNTRACED_HEADER_DTG_DENIED", "INDEX_METHOD_READ_GATE",
    "CONSENT_ASK", "CONSENT_DENIED_HEADLESS",
}


def lint_mod():
    from lib import catalogue_lint
    return catalogue_lint


def good_entry(**over):
    e = {"id": "topic.ics-travel", "kind": "topic", "match": {"words": ["itinerary"]},
         "in_place": {"path_exists": "overlay/skills/query-travel"},
         "text": "The ics-travel pack answers trip questions. Install: "
                 "`python3 scripts/guide-user.py pack install ics-travel`",
         "key": None, "anchor": "packs/ics-travel/README.md#install", "harness": "both"}
    e.update(over)
    return e


def codes(findings, ident=None):
    out = set()
    for f in findings:
        code, _, rest = f.partition(" ")
        if ident is None or rest.startswith(ident + ":"):
            out.add(code)
    return out


class TestCensus(unittest.TestCase):
    def test_refusal_kinds_read_from_code(self) -> None:
        found = lint_mod().refusal_kinds(REPO_ROOT)
        self.assertTrue(KNOWN_KINDS <= found, f"census missed: {sorted(KNOWN_KINDS - found)}")
        self.assertNotIn("HARD_STOPS_OK", found)

    def test_anchor_resolution(self) -> None:
        m = lint_mod()
        sec = m.anchor_section(REPO_ROOT, "docs/operations/04_walkthroughs_uc1_to_uc7.md#uc5--read-only-executive-peer-review")
        self.assertIsNotNone(sec)
        self.assertIn("Anti-Sycophancy Gate", sec)
        self.assertNotIn("UC6", sec, "a section stops at the next heading of its level")
        self.assertIsNotNone(m.anchor_section(REPO_ROOT, "docs/reference/03_configuration_2mod1_toml.md"))
        self.assertIsNone(m.anchor_section(REPO_ROOT, "docs/operations/04_walkthroughs_uc1_to_uc7.md#no-such"))
        self.assertIsNone(m.anchor_section(REPO_ROOT, "docs/nope.md"))


class TestLintRefusesBadInput(unittest.TestCase):
    """One fault per case; the named code must appear for that entry."""

    def run_one(self, entry, exempt=None):
        return lint_mod().lint(REPO_ROOT, [entry], exempt or {}, coverage=False)

    def test_good_entry_is_clean(self) -> None:
        self.assertEqual(self.run_one(good_entry()), [])

    def test_bad_id(self) -> None:
        self.assertIn("BAD_ID", codes(self.run_one(good_entry(id="Topic ics"))))
        self.assertIn("BAD_ID", codes(self.run_one(good_entry(id="skill.ics-travel"))), "id prefix must be the kind")

    def test_duplicate_id(self) -> None:
        f = lint_mod().lint(REPO_ROOT, [good_entry(), good_entry()], {}, coverage=False)
        self.assertIn("DUPLICATE_ID", codes(f))

    def test_unknown_kind(self) -> None:
        self.assertIn("BAD_KIND", codes(self.run_one(good_entry(id="banner.x", kind="banner"))))

    def test_unknown_key(self) -> None:
        self.assertIn("UNKNOWN_KEY", codes(self.run_one(good_entry(key="hard_stops.no_such_key"))))

    def test_bad_anchor_file_and_fragment(self) -> None:
        self.assertIn("BAD_ANCHOR", codes(self.run_one(good_entry(anchor="packs/ics-travel/NOPE.md"))))
        self.assertIn("BAD_ANCHOR", codes(self.run_one(good_entry(anchor="packs/ics-travel/README.md#nope"))))

    def test_unknown_skill_script_command(self) -> None:
        self.assertIn("UNKNOWN_SKILL", codes(self.run_one(
            {"id": "skill.nope", "kind": "skill", "match": {"skill": "nope"}, "text": "x"})))
        self.assertIn("UNKNOWN_SCRIPT", codes(self.run_one(
            {"id": "script.nope", "kind": "script", "match": {"script": "nope"}, "text": "x"})))
        self.assertIn("UNKNOWN_SKILL", codes(self.run_one(
            {"id": "command.nope", "kind": "command", "match": {"command": "nope"}, "text": "x"})))

    def test_text_names_missing_script_or_pack(self) -> None:
        self.assertIn("UNKNOWN_SCRIPT", codes(self.run_one(good_entry(text="Run `python3 scripts/no-such.py`."))))
        self.assertIn("UNKNOWN_PACK", codes(self.run_one(good_entry(
            text="Install: `python3 scripts/guide-user.py pack install no-such-pack`"))))

    def test_text_names_missing_setting(self) -> None:
        self.assertIn("UNKNOWN_KEY", codes(self.run_one(good_entry(text="Set `[hard_stops] no_such_key`."))))

    def test_in_place_names_no_pack_skill(self) -> None:
        self.assertIn("BAD_IN_PLACE", codes(self.run_one(good_entry(in_place={"path_exists": "overlay/skills/nope"}))))
        self.assertIn("BAD_IN_PLACE", codes(self.run_one(good_entry(in_place={"setting": "workspace.nope",
                                                                              "equals": "x"}))))

    def test_topic_needs_words_and_avoids_vocabulary(self) -> None:
        self.assertIn("NO_MATCH", codes(self.run_one(good_entry(match={"words": []}))))
        self.assertIn("TOPIC_COLLISION", codes(self.run_one(good_entry(match={"words": ["tripwire"]}))))
        self.assertIn("TOPIC_COLLISION", codes(self.run_one(good_entry(match={"words": ["preflight"]}))))
        self.assertIn("TOPIC_COLLISION", codes(self.run_one(good_entry(match={"words": ["watch"]}))))
        self.assertIn("TOPIC_COLLISION", codes(self.run_one(good_entry(match={"words": ["calendar"]}))),
                      "spec §11: calendar alone is not an ics-travel word")

    def test_refusal_kind_must_exist(self) -> None:
        e = {"id": "refusal.nope", "kind": "refusal", "match": {"refusal": "NO_SUCH_KIND"}, "text": "x",
             "anchor": "docs/reference/03_configuration_2mod1_toml.md"}
        self.assertIn("UNKNOWN_REFUSAL", codes(self.run_one(e)))

    def test_refusal_needs_anchor(self) -> None:
        e = {"id": "refusal.zsh-pipestatus", "kind": "refusal", "match": {"refusal": "ZSH_PIPESTATUS"},
             "text": "x", "key": "hard_stops.block_zsh_traps"}
        self.assertIn("NO_ANCHOR", codes(self.run_one(e)))

    def test_rendered_hint_limit(self) -> None:
        self.assertIn("TOO_LONG", codes(self.run_one(good_entry(text="x" * 400))))

    def test_excerpt_limit_and_source(self) -> None:
        anchor = "docs/operations/04_walkthroughs_uc1_to_uc7.md#uc5--read-only-executive-peer-review"
        ok = {"id": "excerpt.peer-review", "kind": "excerpt", "match": {"skill": "peer-review"},
              "text": "Both `## VERIFIED` and `## NOT VERIFIED` must be non-empty (Anti-Sycophancy Gate)",
              "anchor": anchor}
        self.assertEqual(self.run_one(ok), [])
        self.assertIn("EXCERPT_NOT_IN_SOURCE", codes(self.run_one(dict(ok, text="Peer review is always optional."))))
        self.assertIn("TOO_LONG", codes(self.run_one(dict(ok, text="Both " * 130))))
        self.assertIn("NO_MATCH", codes(self.run_one(dict(ok, match={}))))

    def test_bad_exemptions(self) -> None:
        m = lint_mod()
        f = m.lint(REPO_ROOT, [], {"refusal": {"CONSENT_ASK": ""}}, coverage=False)
        self.assertIn("BAD_EXEMPTION", codes(f))
        f = m.lint(REPO_ROOT, [], {"refusal": {"NO_SUCH_KIND": "reason"}}, coverage=False)
        self.assertIn("STALE_EXEMPTION", codes(f))
        f = m.lint(REPO_ROOT, [], {"packs": {"no-such-pack": "reason"}}, coverage=False)
        self.assertIn("STALE_EXEMPTION", codes(f))


class TestCoverage(unittest.TestCase):
    """The other direction: what 2mod1 has must have an entry or a reasoned exemption."""

    def test_empty_catalogue_reports_every_gap(self) -> None:
        f = lint_mod().lint(REPO_ROOT, [], {}, coverage=True)
        c = codes(f)
        for code in ("UNCOVERED_PACK", "UNCOVERED_KEY", "UNCOVERED_REFUSAL", "UNCOVERED_SCRIPT"):
            self.assertIn(code, c)
        self.assertTrue(any(x.startswith("UNCOVERED_REFUSAL BACKTICK_HEREDOC:") for x in f),
                        "the v0.10.0 refusal kinds are covered too")
        self.assertTrue(any(x.startswith("UNCOVERED_PACK mac-posture:") for x in f))
        self.assertTrue(any(x.startswith("UNCOVERED_KEY hard_stops.index_method_read_gate:") for x in f))
        self.assertTrue(any(x.startswith("UNCOVERED_SCRIPT verify-install:") for x in f))

    def test_exemption_covers(self) -> None:
        f = lint_mod().lint(REPO_ROOT, [], {"refusal": {"CONSENT_ASK": "an ask, not a refusal"}}, coverage=True)
        self.assertFalse(any(x.startswith("UNCOVERED_REFUSAL CONSENT_ASK:") for x in f))


class TestShippedCatalogue(unittest.TestCase):
    def load(self):
        return (json.loads(CATALOGUE_FILE.read_text(encoding="utf-8")),
                json.loads(EXEMPT_FILE.read_text(encoding="utf-8")) if EXEMPT_FILE.is_file() else {})

    def test_shipped_catalogue_lints_clean(self) -> None:
        cat, exempt = self.load()
        self.assertEqual(lint_mod().lint(REPO_ROOT, cat, exempt, coverage=True), [])

    def test_sbs_entries_present(self) -> None:
        cat, _ = self.load()
        ids = {e["id"] for e in cat}
        for want in ("topic.ics-travel", "topic.mac-posture", "skill.open-project", "skill.close-project",
                     "script.setup-2mod1", "refusal.general", "refusal.overlay", "refusal.backtick-heredoc"):
            self.assertIn(want, ids)
        self.assertTrue(any(e["kind"] == "excerpt" for e in cat))


class TestShippedCatalogueBehaviour(unittest.TestCase):
    """The shipped entries through the engine's own matching (lib.guidance), not the lint's view of them."""

    def guide(self):
        from lib import guidance

        class _Session:
            def __init__(self):
                self.shown, self.turn, self.pending_skills, self.dirty = [], 0, [], False

            def mark(self, hid):
                self.shown.append(hid)

        g = guidance.Guide.__new__(guidance.Guide)
        g.root, g.cfg, g.harness = REPO_ROOT, {"workspace": {"mode": "1mod"}, "guidance": {"level": "guided"}}, "claude"
        g.catalogue = json.loads(CATALOGUE_FILE.read_text(encoding="utf-8"))
        g.muted, g.session, g.turn_cap, g.session_cap = set(), _Session(), 9, 99
        return g

    def test_topic_words(self) -> None:
        from lib import guidance
        g = self.guide()
        orig = guidance.in_place
        guidance.in_place = lambda e, r, c: False
        try:
            self.assertTrue(any("topic.ics-travel" in h for h in g.topics("what is on my itinerary next week?")))
            self.assertFalse(any("topic.ics-travel" in h for h in self.guide().topics("add lunch to my calendar")))
            self.assertTrue(any("topic.mac-posture" in h for h in self.guide().topics("is FileVault on?")))
        finally:
            guidance.in_place = orig

    def test_excerpt_follows_its_skill(self) -> None:
        cat = json.loads(CATALOGUE_FILE.read_text(encoding="utf-8"))
        ex = next(e for e in cat if e["kind"] == "excerpt")
        name = ex["match"].get("skill") or ex["match"].get("command")
        hints = self.guide().after(name, ("skill",))
        self.assertTrue(any(ex["id"] in h for h in hints), "after() offers the excerpt for its skill")

    def test_each_refusal_explains_its_kind(self) -> None:
        cat = json.loads(CATALOGUE_FILE.read_text(encoding="utf-8"))
        checked = 0
        for e in cat:
            if e["kind"] != "refusal" or e["match"]["refusal"] in ("general", "overlay"):
                continue
            text = self.guide().explain(e["match"]["refusal"] + ": something")
            self.assertIn(e["id"], text or "")
            self.assertLessEqual(len(text.encode("utf-8")), 400, e["id"])
            checked += 1
        self.assertGreaterEqual(checked, 10, "the shipped catalogue explains the hard-stop kinds")

    def test_unknown_kind_gets_the_general_entry(self) -> None:
        cat = json.loads(CATALOGUE_FILE.read_text(encoding="utf-8"))
        general = next(e for e in cat if e["kind"] == "refusal" and e["match"]["refusal"] == "general")
        text = self.guide().explain("SOME_FUTURE_KIND: x") or ""
        self.assertIn(general["text"].split("{kind}")[0][:30], text)
        self.assertIn("SOME_FUTURE_KIND", text)


if __name__ == "__main__":
    unittest.main()
