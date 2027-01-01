#!/usr/bin/env python3
# DTG: 202612311526 | STATUS: CURRENT
"""Coverage the S6 test review found missing (#2mod1_guided_mode S6.1, B2, B3, B6, B7).

B2: the shipped catalogue through the real hooks, unmocked. B3: `help = "some"` and `"less"` select their lesson
sections. B6: standard-level output for the events and kinds the first golden left out, against a second golden
whose main-branch cases were captured from v0.10.0 (`cf88833`). B7: hint sizes with the longest refusal kind and the
Antigravity label; `pack install` with the skill sync, in a clone.

Run `python3 tests/test_guidance_s6_coverage.py --write-golden <root> main|branch` to capture the second golden's
`main` or `branch` cases from the 2mod1 checkout at <root> (it captures twice and refuses unless the two match).
"""
from __future__ import annotations

import json
import re
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from guidance_isolation import isolated_env  # noqa: E402
from test_guidance_engine import LABEL, Sandbox  # noqa: E402
from test_guidance_obvious import clean_env, clone, run  # noqa: E402
from test_guidance_tutor import Box  # noqa: E402

SHIPPED = json.loads((REPO_ROOT / "guidance" / "catalogue.json").read_text(encoding="utf-8"))
GOLDEN2 = REPO_ROOT / "tests" / "fixtures" / "guidance_baseline_standard_events.json"
FIXTURE_LESSONS = REPO_ROOT / "tests" / "fixtures" / "guidance_lessons"

# (name, event, harness, payload, source): standard-level inputs the first golden did not hold. `main` cases exist
# on v0.10.0 and must match it byte for byte; `branch` cases are guided-mode's accepted standard-level change (D13).
GOLDEN2_INPUTS = [
    ("session_start_claude", "session_start", "claude", {"session_id": "s-g2", "hook_event_name": "SessionStart"},
     "main"),
    ("session_start_agy", "session_start", "agy", {"conversationId": "c-g2"}, "main"),
    ("bash_deny_claude", "pre_tool_use", "claude",
     {"session_id": "s-g2", "tool_name": "Bash", "tool_input": {"command": "echo $PIPESTATUS"}}, "main"),
    ("bash_deny_agy", "pre_tool_use", "agy",
     {"conversationId": "c-g2", "toolCall": {"name": "run_command", "args": {"CommandLine": "echo $PIPESTATUS"}}},
     "main"),
    ("consent_ask_claude", "pre_tool_use", "claude",
     {"session_id": "s-g2", "tool_name": "Bash", "tool_input": {"command": "python3 scripts/guide-user.py level guided"}},
     "branch"),
    ("consent_ask_agy", "pre_tool_use", "agy",
     {"conversationId": "c-g2", "toolCall": {"name": "run_command",
                                             "args": {"CommandLine": "python3 scripts/guide-user.py level guided"}}},
     "branch"),
]


def _mask(text: str, root: Path) -> str:
    text = text.replace(str(root), "<root>")
    text = re.sub(r"DTG=\d{12}", "DTG=<masked>", text)
    return re.sub(r"\b\d{12}\b", "<dtg>", text)


def capture(root: Path, names: set[str] | None = None) -> dict:
    out = {}
    with tempfile.TemporaryDirectory() as tmp:
        base = Path(tmp)
        (base / "overlay").mkdir()
        # The read gate is off so each case reaches the check it names (it fires first on Antigravity). The update
        # check is off because its answer depends on the network and on the releases published after this checkout.
        (base / "overlay" / "2mod1.overlay.toml").write_text(
            '[guidance]\nlevel = "standard"\n\n[hard_stops]\nindex_method_read_gate = false\n\n[updates]\ncheck = false\n', encoding="utf-8")
        env = isolated_env(base, PYTHONHASHSEED="0")
        for name, event, harness, payload, _ in GOLDEN2_INPUTS:
            if names is not None and name not in names:
                continue
            p = subprocess.run([sys.executable, str(root / "scripts" / "run-hook.py"), event, "--harness", harness],
                               input=json.dumps(payload), capture_output=True, text=True, cwd=str(root), env=env)
            out[name] = {"rc": p.returncode, "stdout": _mask(p.stdout, root), "stderr": _mask(p.stderr, root)}
    return out


class TestShippedCatalogueThroughTheHooks(unittest.TestCase):
    """B2: the real catalogue, Guide and in_place, through emit-guidance.py and run-hook.py."""

    def setUp(self) -> None:
        self.sb = Sandbox("guided", catalogue=SHIPPED)
        self.addCleanup(self.sb.close)

    def test_topic(self) -> None:
        rc, out, err = self.sb.emit("user_prompt_submit", "claude",
                                    {"session_id": "s-b2", "prompt": "check my itinerary", "hook_event_name": "x"})
        self.assertEqual(rc, 0, err)
        self.assertIn("topic.ics-travel", out)

    def test_skill_chain_and_excerpt(self) -> None:
        rc, out, err = self.sb.emit("post_tool_use", "claude",
                                    {"session_id": "s-b2b", "tool_name": "Skill", "tool_input": {"skill": "open-project"}})
        self.assertEqual(rc, 0, err)
        self.assertIn("skill.open-project", out)
        self.assertIn("excerpt.open-project", out)

    def test_refusal(self) -> None:
        rc, out, _ = self.sb.hook("pre_tool_use", "claude",
                                  {"session_id": "s-b2c", "tool_name": "Write",
                                   "tool_input": {"file_path": "2mod1.toml", "content": "x"}})
        self.assertEqual(rc, 2)
        doc = json.loads(out.strip().splitlines()[-1])
        self.assertTrue(doc["reason"].startswith("PROTECTED_PATH_DENIED"))
        self.assertIn("refusal.", doc.get("systemMessage", ""))

    def test_agy_topic_carries_the_label(self) -> None:
        rc, out, err = self.sb.emit("pre_invocation", "agy",
                                    {"conversationId": "c-b2", "invocationNum": 0, "lastUserInput": "my itinerary"})
        self.assertEqual(rc, 0, err)
        self.assertIn(LABEL, out)
        self.assertIn("topic.ics-travel", out)


class TestHelpLevelSelectsTheSection(unittest.TestCase):
    """B3: the help setting chooses the lesson section that `lesson show` prints."""

    def test_some_and_less(self) -> None:
        for level, want, absent in (("some", "PACKS-SOME", "PACKS-MORE"), ("less", "PACKS-LESS", "PACKS-MORE"),
                                    ("more", "PACKS-MORE", "PACKS-SOME")):
            with self.subTest(help=level):
                box = Box("guided", f'help = "{level}"\n', lessons=FIXTURE_LESSONS)
                self.addCleanup(box.close)
                out = box.guide("lesson", "show", "packs").stdout
                self.assertIn(want, out)
                self.assertNotIn(absent, out)


class TestStandardLevelGoldenForMoreEvents(unittest.TestCase):
    """B6: session start, Bash refusals and the consent ask at the standard level, against the second golden."""

    def test_matches_the_golden(self) -> None:
        golden = json.loads(GOLDEN2.read_text(encoding="utf-8"))
        self.assertEqual(set(golden["cases"]), {x[0] for x in GOLDEN2_INPUTS})
        self.assertEqual(capture(REPO_ROOT), golden["cases"])

    def test_emit_guidance_prints_nothing_for_the_other_events(self) -> None:
        sb = Sandbox("standard")
        self.addCleanup(sb.close)
        for event, payload in (("post_tool_use", {"session_id": "s", "tool_name": "Skill",
                                                  "tool_input": {"skill": "open-project"}}),
                               ("user_prompt_expansion", {"session_id": "s", "command_name": "open-project",
                                                          "prompt": "x"})):
            with self.subTest(event=event):
                self.assertEqual(sb.emit(event, "claude", payload)[:2], (0, ""))
        self.assertEqual(sb.state_files(), {})


class TestSizesAndPackSync(unittest.TestCase):
    """B7: the size check uses the longest refusal kind and the Antigravity label; pack install runs the sync."""

    def test_every_hint_fits_with_the_longest_kind_and_the_label(self) -> None:
        from lib import catalogue_lint, guidance
        longest = max(catalogue_lint.refusal_kinds(REPO_ROOT), key=len)
        for e in SHIPPED:
            body = guidance.render(e, kind=longest, script="overlay-hook.py")
            limit = 600 if e["kind"] == "excerpt" else 400
            with self.subTest(entry=e["id"]):
                self.assertLessEqual(len(body.encode()), limit)
                self.assertLessEqual(len(f"{LABEL}\n{body}".encode()), limit + len(LABEL.encode()) + 1)

    def test_pack_install_syncs_the_skill_in_a_clone(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = clone(Path(tmp))
            self.assertEqual(run(ws, "scripts/setup-2mod1.py").returncode, 0)
            r = run(ws, "scripts/guide-user.py", "pack", "install", "ics-travel")
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            self.assertTrue((ws / ".claude" / "skills" / "query-travel" / "SKILL.md").is_file())
            self.assertTrue((ws / ".agents" / "skills" / "query-travel" / "SKILL.md").is_file())
            self.assertEqual(run(ws, "scripts/sync-skills.py", "--check").returncode, 0)


class TestEveryShippedFileCarriesItsStamp(unittest.TestCase):
    """K2 (found in S6.1): 2mod1's own DTG check over the whole tree passes; the S4.1 lessons carried no stamp."""

    def test_check_dtg_stamps_all(self) -> None:
        p = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "check-dtg-stamps.py"), "--all"],
                           capture_output=True, text=True, cwd=str(REPO_ROOT), env=clean_env())
        self.assertEqual(p.returncode, 0, p.stderr)


def _write_golden(root: Path, source: str) -> int:
    names = {x[0] for x in GOLDEN2_INPUTS if x[4] == source}
    first, second = capture(root, names), capture(root, names)
    if first != second:
        print("two captures differ; not written", file=sys.stderr)
        return 1
    try:
        old = json.loads(GOLDEN2.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        old = {"cases": {}}
    old.setdefault("cases", {}).update(first)
    old["_note"] = "standard level; `main` cases captured from v0.10.0 (cf88833), `branch` cases from guided-mode"
    GOLDEN2.write_text(json.dumps(old, indent=2, sort_keys=True) + "\n", encoding="utf-8")
    print(f"wrote {len(first)} case(s) from {root}")
    return 0


if __name__ == "__main__":
    if len(sys.argv) == 4 and sys.argv[1] == "--write-golden" and sys.argv[3] in ("main", "branch"):
        raise SystemExit(_write_golden(Path(sys.argv[2]).resolve(), sys.argv[3]))
    unittest.main()
