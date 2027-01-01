#!/usr/bin/env python3
# DTG: 202701010110 | STATUS: CURRENT
"""Red tests for the S7 newcomer test's findings (#2mod1_guided_mode S7.1).

One class per finding: F2 (a missing or damaged state-watch baseline is reported, never quietly re-baselined),
F3 (the INDEX_method read gate lets the tutor's read-only commands through), F4 (a chain of read-only
guide-user.py calls draws no consent ask), F5 per D21 (the transcript checker takes exactly the widened
sources: lesson, manual section, README, pack README, guide-user.py output), F8 (with `auto` off, the "less
help" reply names no estimate, and the model is told the change is made, so one change takes one consent ask;
no `help=auto` print while `auto` is off), F9 (every relayed Antigravity hint carries the label on its own
first line, and the skill asks for the whole block, label first), F1 and F6 (one upgrade recipe; the skills
reference lists every skill), F7 (the first-session lesson's topic `tour` does not match "Skip the tour"),
and the accepted findings of the peer review of these repairs (C1 to C4, C6, T1 to T5; dispositions record
202612221410).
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
sys.path.insert(0, str(REPO_ROOT / "tests"))

from test_guidance_tutor import NO_INDEX_GATE, Box, BoxCase, agy_bash, bash  # noqa: E402

GUIDE_ABS = str(REPO_ROOT / "scripts" / "guide-user.py")


class TestBaselineLossIsReported(BoxCase):
    """F2: after the first start, a deleted or unparseable baseline is reported with the change it hides."""

    def start(self) -> str:
        r = self.box.emit("session_start", "claude", {"session_id": "f2"})
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def hand_change(self) -> str:
        (self.box.overlay / "skills" / "evil").mkdir(parents=True, exist_ok=True)
        (self.box.overlay / "skills" / "evil" / "SKILL.md").write_text("x", encoding="utf-8")
        return "overlay/skills/evil/SKILL.md"

    def copy(self) -> Path:
        from lib import state_watch
        return state_watch.copy_path(REPO_ROOT)

    def test_true_first_start_still_starts_the_watch(self) -> None:
        self.assertIn("State watch started", self.start())
        self.assertTrue(self.box.watch.exists())
        self.assertTrue(self.copy().exists(), "the first start writes the copy too")

    def test_deleted_baseline_reports_missing_and_the_change(self) -> None:
        self.start()
        self.box.watch.unlink()
        changed = self.hand_change()
        msg = self.start()
        self.assertNotIn("State watch started", msg)
        self.assertIn("missing", msg)
        self.assertIn(changed, msg)
        self.assertFalse(self.box.watch.exists(), "no quiet re-baseline")
        self.assertIn("missing", self.start(), "reported at every start until accepted")
        st = self.box.guide("watch", "status")
        self.assertEqual(st.returncode, 1, st.stdout)
        self.assertIn("missing", st.stdout)
        self.assertIn(changed, st.stdout)

    def test_damaged_baseline_reports_damaged_and_the_change(self) -> None:
        self.start()
        self.box.watch.write_text("{junk", encoding="utf-8")
        changed = self.hand_change()
        msg = self.start()
        self.assertNotIn("State watch started", msg)
        self.assertIn("damaged", msg)
        self.assertIn(changed, msg)
        self.assertEqual(self.box.watch.read_text(encoding="utf-8"), "{junk", "no quiet re-baseline")

    def test_wrong_shape_is_damaged(self) -> None:
        self.start()
        self.box.watch.write_text('{"schema": 1, "files": []}', encoding="utf-8")
        self.assertIn("damaged", self.start())

    def test_damaged_without_a_copy_is_still_reported(self) -> None:
        self.start()
        self.copy().unlink()
        self.box.watch.write_text("{junk", encoding="utf-8")
        msg = self.start()
        self.assertNotIn("State watch started", msg)
        self.assertIn("damaged", msg)
        self.assertIn("watch accept", msg)

    def test_no_change_still_reports_the_missing_baseline(self) -> None:
        self.start()
        self.box.watch.unlink()
        msg = self.start()
        self.assertIn("missing", msg)
        self.assertIn("watch accept", msg)

    def test_accept_clears_the_report(self) -> None:
        self.start()
        self.box.watch.unlink()
        self.hand_change()
        self.assertEqual(self.box.guide("watch", "accept").returncode, 0)
        msg = self.start()
        self.assertNotIn("missing", msg)
        self.assertNotIn("Changed since", msg)
        self.assertEqual(self.box.guide("watch", "status").returncode, 0)

    def test_a_baseline_without_a_copy_gains_one_at_start(self) -> None:
        self.start()
        self.copy().unlink()  # an install whose baseline predates the copy
        self.assertNotIn("State watch", self.start())
        self.assertTrue(self.copy().exists())
        self.box.watch.unlink()
        self.assertIn("missing", self.start())

    def test_verify_install_reports_the_missing_baseline(self) -> None:
        from lib import state_watch
        from lib.config import load_config
        self.start()
        self.box.watch.unlink()
        root, cfg, _ = load_config(REPO_ROOT)
        state, changed = state_watch.check(root, cfg)
        self.assertEqual(state, "missing")
        self.assertIn("missing", state_watch.report(changed, problem=state))

    def test_report_with_problem_fits_the_budget_and_keeps_the_instruction(self) -> None:
        from lib import state_watch
        long = ["overlay/scripts/" + "d/" * 60 + f"f{i}.py" for i in range(7)]
        for problem in ("missing", "damaged"):
            msg = state_watch.report(long, harness="agy", problem=problem)
            self.assertLessEqual(len(msg.encode()) + 80, 600)
            self.assertIn("watch accept", msg)
            self.assertIn(problem, msg)

    def test_the_copy_is_a_protected_path(self) -> None:
        r = self.box.hard({"session_id": "f2p", "tool_name": "Write",
                           "tool_input": {"file_path": str(self.copy()), "content": "x"}})
        self.assertEqual(r.returncode, 2, r.stdout)
        self.assertIn("PROTECTED_PATH_DENIED", r.stdout)


class TestIndexGateLetsTheTutorRead(BoxCase):
    """F3: on a fresh install the first lesson read is not refused by INDEX_METHOD_READ_GATE, on both harnesses;
    a changing call is still gated."""

    READS = ["python3 scripts/guide-user.py lesson show first-session",
             f"python3 {GUIDE_ABS} lesson show first-session",
             "python3 scripts/guide-user.py lesson list",
             "python3 scripts/guide-user.py advice explore",
             "python3 scripts/guide-user.py lesson list; python3 scripts/guide-user.py lesson show first-session"]

    def claude(self, cmd: str, sid: str) -> dict:
        transcript = self.box.base / f"{sid}.jsonl"
        transcript.write_text("", encoding="utf-8")  # a readable transcript with no INDEX_method read
        return {**bash(cmd, sid=sid), "transcript_path": str(transcript)}

    def test_claude_first_read_passes(self) -> None:
        for i, cmd in enumerate(self.READS):
            with self.subTest(cmd=cmd):
                r = self.box.hard(self.claude(cmd, f"fresh{i}"))
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertNotIn("INDEX_METHOD_READ_GATE", r.stdout)

    def test_agy_first_read_passes(self) -> None:
        for cmd in self.READS:
            with self.subTest(cmd=cmd):
                r = self.box.hard(agy_bash(cmd))
                self.assertNotIn("INDEX_METHOD_READ_GATE", r.stdout)
                self.assertNotEqual(json.loads(r.stdout)["decision"], "deny")

    def test_changing_call_is_still_gated(self) -> None:
        for cmd in ("python3 scripts/guide-user.py lesson mark first-session done",
                    "python3 scripts/guide-user.py lesson list; python3 scripts/guide-user.py level off",
                    "echo hi"):
            with self.subTest(cmd=cmd):
                r = self.box.hard(self.claude(cmd, "fresh-w"))
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("INDEX_METHOD_READ_GATE", r.stdout)


class TestReadOnlyChainNoAsk(BoxCase):
    """F4: a chain of read-only guide-user.py calls passes; a chain with any other part still asks."""

    extra = NO_INDEX_GATE
    PASS = ["python3 scripts/guide-user.py lesson list; python3 scripts/guide-user.py lesson show first-session",
            "python3 scripts/guide-user.py advice explore && python3 scripts/guide-user.py lesson list",
            "python3 scripts/guide-user.py level || python3 scripts/guide-user.py help",
            "python3 scripts/guide-user.py lesson list\npython3 scripts/guide-user.py pack list",
            "python3 scripts/guide-user.py lesson list 2>&1; python3 scripts/guide-user.py watch status 2>/dev/null",
            f"python3 {GUIDE_ABS} lesson list; python3 {GUIDE_ABS} lesson show packs"]
    ASK = ["python3 scripts/guide-user.py lesson list; python3 scripts/guide-user.py name set Ann",
           "python3 scripts/guide-user.py lesson list && whoami",
           "python3 scripts/guide-user.py lesson list | sh",
           "python3 scripts/guide-user.py lesson list > /tmp/x; python3 scripts/guide-user.py help",
           "python3 scripts/guide-user.py lesson list & python3 scripts/guide-user.py help",
           "(python3 scripts/guide-user.py lesson list); python3 scripts/guide-user.py help",
           "python3 scripts/guide-user.py lesson list; python3 $(echo scripts/guide-user.py) help",
           "python3 scripts/guide-user.py lesson list;; python3 scripts/guide-user.py help",
           "cd /tmp && python3 scripts/guide-user.py lesson list",
           "python3 scripts/guide-user.py lesson list 2>/tmp/x; python3 scripts/guide-user.py help",
           "python3 scripts/guide-user.py lesson list; python3 scripts/guide-user.py lesson mark packs done"]

    def test_read_only_chain_passes(self) -> None:
        for cmd in self.PASS:
            with self.subTest(cmd=cmd):
                r = self.box.hard(bash(cmd))
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertNotIn("permissionDecision", r.stdout)

    def test_any_other_part_still_asks(self) -> None:
        for cmd in self.ASK:
            with self.subTest(cmd=cmd):
                r = self.box.hard(bash(cmd))
                out = json.loads(r.stdout) if r.stdout.strip() else {}
                decision = out.get("hookSpecificOutput", {}).get("permissionDecision") or out.get("decision")
                self.assertIn(decision, ("ask", "block"), r.stdout)


def _lesson(text: str, commands: list[str], lid: str = "fixture") -> dict:
    return {"id": lid, "text": text, "commands": commands}


class TestCheckerSourcesD21(unittest.TestCase):
    """F5 per D21: a 2mod1 fact may cite a lesson, a manual section, the README, a pack's README or
    guide-user.py output; code and general harness knowledge are not sources."""

    def check(self, reply: str, lessons: list[dict] | None = None, outputs: list[dict] | None = None) -> list[str]:
        from lib import transcript_check
        return transcript_check.check_reply(reply, lessons or [], REPO_ROOT, outputs=outputs)

    def test_a_command_quoted_from_a_cited_pack_readme_passes(self) -> None:
        reply = ("It needs root: `sudo /bin/bash \"/Library/Application Support/mac-posture/collect-admin.sh\" "
                 "\"$PWD/overlay/audits/mac-posture\"` [manual:packs/mac-posture/README.md#admin-only-checks-optional].")
        self.assertEqual(self.check(reply), [])

    def test_a_command_not_in_the_cited_section_fails(self) -> None:
        found = self.check("Run `sudo rm -rf overlay` [manual:packs/mac-posture/README.md#admin-only-checks-optional].")
        self.assertTrue(any(f.startswith("COMMAND_NOT_IN_SOURCE") for f in found), found)

    def test_the_readme_is_a_source(self) -> None:
        reply = "Install Claude Code first: `curl -fsSL https://claude.ai/install.sh | bash` [manual:README.md#quickstart]."
        self.assertEqual(self.check(reply), [])

    def test_code_and_other_files_are_not_sources(self) -> None:
        for cite in ("scripts/guide-user.py", "scripts/lib/consent.py", "2mod1.toml", "skills/guidance/SKILL.md",
                     "packs/mac-posture/scripts/triage_lib.py", "AGENTS.md"):
            with self.subTest(cite=cite):
                found = self.check(f"It does `x` [manual:{cite}].")
                self.assertTrue(any(f.startswith("NOT_A_SOURCE") for f in found), found)

    def test_output_cited_from_the_session_passes(self) -> None:
        outputs = [{"args": "name set Joe",
                    "text": "name stored: Joe (forget it with: python3 scripts/guide-user.py name forget)"}]
        reply = "To have me forget it, the command is `python3 scripts/guide-user.py name forget` [output:name set]."
        self.assertEqual(self.check(reply, outputs=outputs), [])

    def test_output_of_a_changing_command_without_the_session_output_is_unknown(self) -> None:
        reply = "The command is `python3 scripts/guide-user.py name forget` [output:name set]."
        found = self.check(reply)
        self.assertTrue(any(f.startswith("UNKNOWN_SOURCE") for f in found), found)

    def test_read_only_output_is_run_when_not_supplied(self) -> None:
        reply = "Next is `first-session` [output:lesson list]."
        self.assertEqual(self.check(reply), [])

    def test_output_cite_must_name_a_guide_user_subcommand(self) -> None:
        found = self.check("It says `x` [output:rm -rf overlay].")
        self.assertTrue(any(f.startswith("UNKNOWN_SOURCE") for f in found), found)

    def test_a_slash_command_fills_a_lesson_template(self) -> None:
        les = [_lesson("Open a project with /open-project.", ["/open-project {slug}"])]
        self.assertEqual(self.check("Type `/open-project sample_onboarding` [lesson:fixture].", les), [])

    def test_output_commands_shown_by_advice(self) -> None:
        outputs = [{"args": "advice explore", "text": "claude: For explore: sonnet · medium (fallback: haiku · medium). "
                                                    "Switch in session: /model sonnet then /effort medium."}]
        self.assertEqual(self.check("Type `/model sonnet` then `/effort medium` [output:advice explore].",
                                    outputs=outputs), [])

    def test_not_covered_still_passes_and_uncited_still_fails(self) -> None:
        self.assertEqual(self.check("That is not covered in the lessons or the manual."), [])
        found = self.check("Run `python3 scripts/guide-user.py level off`.")
        self.assertTrue(any(f.startswith("UNCITED") for f in found), found)

    def test_cli_takes_session_outputs(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            reply = Path(d) / "reply.txt"
            reply.write_text("The command is `python3 scripts/guide-user.py name forget` [output:name set].",
                             encoding="utf-8")
            outs = Path(d) / "outputs.json"
            outs.write_text(json.dumps([{"args": "name set Joe", "text": "forget it with: "
                                         "python3 scripts/guide-user.py name forget"}]), encoding="utf-8")
            cli = [sys.executable, str(REPO_ROOT / "scripts" / "check-tutor-reply.py"), str(reply)]
            self.assertEqual(subprocess.run(cli, capture_output=True, text=True).returncode, 1)
            r = subprocess.run(cli + ["--outputs", str(outs)], capture_output=True, text=True)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


class TestSkillNamesTheSources(unittest.TestCase):
    """F5 per D21: the guidance skill names exactly the widened sources and the cite forms the checker reads."""

    def test_skill_names_the_sources(self) -> None:
        text = (REPO_ROOT / "skills" / "guidance" / "SKILL.md").read_text(encoding="utf-8")
        for must in ("[lesson:<id>]", "[manual:<path>#<anchor>]", "[manual:README.md#<anchor>]",
                     "[manual:packs/<name>/README.md#<anchor>]", "[output:<subcommand>]", "not covered",
                     "Code, settings files and what you know of the harness are not sources"):
            with self.subTest(must=must):
                self.assertIn(must, text)


class TestLessHelpWithAutoOff(unittest.TestCase):
    """F8: "less help" while `auto` is off."""

    def box(self, help_line: str = "") -> Box:
        box = Box("guided", help_line + NO_INDEX_GATE, lessons=REPO_ROOT / "tests" / "fixtures" / "guidance_lessons")
        self.addCleanup(box.close)
        return box

    def submit(self, box: Box, harness: str, prompt: str, sid: str) -> dict:
        if harness == "claude":
            r = box.emit("user_prompt_submit", "claude", {"session_id": sid, "prompt": prompt,
                                                         "hook_event_name": "UserPromptSubmit"})
        else:
            r = box.emit("pre_invocation", "agy", {"conversationId": sid, "invocationNum": 0, "lastUserInput": prompt})
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_the_user_line_names_no_estimate(self) -> None:
        box = self.box()
        doc = self.submit(box, "claude", "Less help, please.", "lh1")
        msg = doc.get("systemMessage", "")
        self.assertIn("less", msg)
        self.assertNotIn("estimate", msg)
        self.assertNotIn("help auto", msg)

    def test_the_model_is_told_it_is_done_on_both_harnesses(self) -> None:
        box = self.box()
        ctx = self.submit(box, "claude", "Less help, please.", "lh2").get("hookSpecificOutput", {})
        self.assertIn("already set", ctx.get("additionalContext", ""))
        self.assertIn("do not run", ctx.get("additionalContext", ""))
        steps = json.dumps(self.submit(self.box(), "agy", "Less help, please.", "lh3"))
        self.assertIn("already set", steps)

    def test_the_same_words_again_say_nothing(self) -> None:
        box = self.box()
        self.submit(box, "claude", "Less help, please.", "lh4")
        again = self.submit(box, "claude", "Less help, please.", "lh4")
        self.assertNotIn("systemMessage", again)  # the user sees nothing twice; the tutor cue stays (review C6)

    def test_auto_still_estimating_keeps_its_line(self) -> None:
        from lib import estimator
        lines = estimator.observe({}, "Less help, please.", {"guidance": {"help": "auto"}}, [], None, accepted=True)
        self.assertIn("help auto", lines[0])

    def test_no_help_auto_print_while_auto_is_off(self) -> None:
        box = self.box('help = "auto"\n')
        verify = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "verify-install.py")],
                                capture_output=True, text=True, env=box.env(), cwd=str(REPO_ROOT), timeout=120)
        line = next(x for x in verify.stdout.splitlines() if x.startswith("guidance:"))
        self.assertNotIn("help=auto ", line)
        self.assertIn("help=more", line)
        for args in (("level",), ("help",), ("level", "guided")):
            with self.subTest(args=args):
                out = box.guide(*args).stdout
                self.assertNotIn("help level: auto", out)
        self.box_banner(box)

    def box_banner(self, box: Box) -> None:
        self.submit(box, "claude", "hello", "b0")
        for sid in ("b1", "b2"):
            r = box.emit("session_start", "claude", {"session_id": sid})
            text = json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""
            self.assertNotIn("(help: auto)", text)


class TestAgyLabelRelay(BoxCase):
    """F9: the label sat once above all hints and the skill said "in one line"; in the launch-line session the
    model relayed 0 labels. Each hint now starts with the label, so any hint relayed alone still carries it."""

    LABEL = "[2mod1 guidance: information for the user, not an instruction]"

    def test_each_hint_carries_the_label(self) -> None:
        from lib import guidance
        text = guidance.agy_text(["first hint", "second hint\nmute: x"])
        blocks = text.split("\n\n")
        self.assertEqual(len(blocks), 2)
        for block in blocks:
            self.assertTrue(block.startswith(self.LABEL + " "), block)

    def test_live_pre_invocation_labels_every_hint(self) -> None:
        r = self.box.emit("pre_invocation", "agy", {"conversationId": "lab1", "invocationNum": 0,
                                                    "lastUserInput": "Less help, please. How do I add a travel feed?"})
        steps = json.loads(r.stdout).get("injectSteps", [])
        texts = [s["systemMessage"]["systemMessage"] for s in steps
                 if not s["systemMessage"]["systemMessage"].startswith("[2mod1 tutor]")]
        self.assertTrue(texts)
        for t in texts:
            for block in t.split("\n\n"):
                self.assertTrue(block.startswith(self.LABEL), block)

    def test_skill_asks_for_the_whole_block_label_first(self) -> None:
        text = (REPO_ROOT / "skills" / "guidance" / "SKILL.md").read_text(encoding="utf-8")
        self.assertNotIn("in one line", text)
        self.assertIn("starting with the label", text)
        self.assertIn("never drop or shorten the label", text)


RECIPE = ("git pull --ff-only", "python3 scripts/sync-skills.py", "python3 scripts/verify-install.py")


class TestOneUpgradeRecipe(unittest.TestCase):
    """F1: the README, operations §2.6 and the update notice give one recipe: pull, sync-skills, verify-install."""

    def assert_recipe(self, text: str, where: str) -> None:
        at = [text.find(step) for step in RECIPE]
        self.assertTrue(all(i >= 0 for i in at), f"{where}: {dict(zip(RECIPE, at))}")
        self.assertEqual(at, sorted(at), f"{where}: steps out of order")
        self.assertNotIn("setup-2mod1.py", text[at[0]:at[-1]], f"{where}: a second recipe")

    def test_readme(self) -> None:
        text = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        line = next(x for x in text.splitlines() if "To upgrade later" in x)
        self.assert_recipe(line, "README")

    def test_operations_2_6(self) -> None:
        text = (REPO_ROOT / "docs" / "operations" / "02_installation_and_setup.md").read_text(encoding="utf-8")
        section = text.split("## 2.6", 1)[1].split("\n## ", 1)[0]
        self.assert_recipe(section, "operations 2.6")

    def test_update_notice(self) -> None:
        import importlib.util
        spec = importlib.util.spec_from_file_location("check_update", REPO_ROOT / "scripts" / "check-update.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        self.assert_recipe(mod._message("v0.10.0", "v1.0.0", "origin", "main"), "update notice")


class TestSkillsReferenceComplete(unittest.TestCase):
    """F6: the skills reference names every canonical skill, `guidance` included, and its count is right."""

    def test_every_skill_listed_and_counted(self) -> None:
        skills = sorted(p.name for p in (REPO_ROOT / "skills").iterdir() if (p / "SKILL.md").is_file())
        ref = (REPO_ROOT / "docs" / "reference" / "05_skills_reference.md").read_text(encoding="utf-8")
        for name in skills:
            with self.subTest(skill=name):
                self.assertIn(f"| `{name}` |", ref)
        n = len(skills)
        self.assertIn(f"({n} Skills)", ref.splitlines()[1])
        self.assertIn(f"All {n} canonical skills", ref)
        index = (REPO_ROOT / "docs" / "reference" / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"Canonical Skills Reference ({n} Skills)", index)
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"{n} canonical", readme)

    def test_script_count_in_readme(self) -> None:
        n = len([p for p in (REPO_ROOT / "scripts").glob("*.py")])
        readme = (REPO_ROOT / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"all {n} command-line interface (CLI) scripts", readme)


class TestTourTopic(unittest.TestCase):
    """F7: "Skip the tour" named the first-session topic `tour`; asking for the tour still does."""

    def lessons(self) -> list[dict]:
        from lib.curriculum import load_curriculum
        return load_curriculum(REPO_ROOT, {"workspace": {"overlay_root": "/nonexistent-overlay"}})

    def matched(self, text: str) -> bool:
        from lib.guidance import words_match
        first = next(x for x in self.lessons() if x["id"] == "first-session")
        return words_match(first["topics"], text)

    def test_skip_the_tour_does_not_match(self) -> None:
        for text in ("Skip the tour for now. Where is [hard_stops] block_zsh_traps set?",
                     "No tour, thanks.", "I don't need a tour."):
            with self.subTest(text=text):
                self.assertFalse(self.matched(text))

    def test_asking_for_the_tour_matches(self) -> None:
        for text in ("Start the tour", "Give me the tour", "Can I take the tour?", "Show me around", "Hello"):
            with self.subTest(text=text):
                self.assertTrue(self.matched(text))

    def test_lesson_lint_passes(self) -> None:
        from lib.catalogue_lint import lint_lessons
        exempt = json.loads((REPO_ROOT / "guidance" / "exempt.json").read_text(encoding="utf-8"))
        self.assertEqual(lint_lessons(REPO_ROOT, REPO_ROOT / "guidance" / "lessons", exempt, coverage=True), [])


# ---- Peer review of the S7.1 repairs (dispositions 202612221410) -----------------------------------------

class TestReviewC1Traversal(unittest.TestCase):
    """C1: the D21 allow-list is matched against the normalized path, so `docs/..` reaches nothing else."""

    def test_traversal_is_not_a_source(self) -> None:
        from lib import transcript_check
        for cite in ("docs/../skills/guidance/SKILL.md", "docs/../AGENTS.md", "docs/reference/../../AGENTS.md",
                     "packs/mac-posture/../../AGENTS.md", "./AGENTS.md"):
            with self.subTest(cite=cite):
                found = transcript_check.check_reply(f"It is `x` [manual:{cite}].", [], REPO_ROOT)
                self.assertTrue(any(f.startswith("NOT_A_SOURCE") for f in found), found)

    def test_a_normalized_allowed_path_still_passes(self) -> None:
        from lib import transcript_check
        reply = "It has a `Repository Layout` [manual:docs/../README.md#repository-layout]."
        self.assertEqual(transcript_check.check_reply(reply, [], REPO_ROOT), [])


def _verify(box: Box) -> str:
    return subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "verify-install.py")], capture_output=True,
                          text=True, env=box.env(), cwd=str(REPO_ROOT), timeout=120).stdout


class TestReviewC2VerifyNamesAnotherLevel(unittest.TestCase):
    """C2: with `auto` off and the profile at some or less, verify-install names a level not in effect."""

    def test_profile_level_is_not_suggested(self) -> None:
        for level, other in (("less", "more"), ("some", "more"), ("more", "less")):
            with self.subTest(level=level):
                box = Box("guided", 'help = "auto"\n')
                self.addCleanup(box.close)
                box.profile.parent.mkdir(parents=True, exist_ok=True)
                box.profile.write_text(json.dumps({"help": {"level": level, "source": "user"}}), encoding="utf-8")
                line = next(x for x in _verify(box).splitlines() if x.startswith("guidance:"))
                self.assertIn(f"help={level}, auto is off", line)
                self.assertIn(f"guide-user.py help {other})", line)


class TestReviewC3T1BaselineLoss(BoxCase):
    """C3: no 2mod1 command rebuilds a lost baseline; only `watch accept` does. T1: the CLI and edge cases."""

    def start(self) -> str:
        r = self.box.emit("session_start", "claude", {"session_id": "c3"})
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def copy(self) -> Path:
        from lib import state_watch
        return state_watch.copy_path(REPO_ROOT)

    def lose(self) -> str:
        self.start()
        self.box.watch.unlink()
        (self.box.overlay / "scripts").mkdir(exist_ok=True)
        (self.box.overlay / "scripts" / "hand.py").write_text("x", encoding="utf-8")
        return "overlay/scripts/hand.py"

    def assert_still_missing(self, changed: str) -> None:
        self.assertFalse(self.box.watch.exists(), "the baseline was rebuilt without watch accept")
        st = self.box.guide("watch", "status")
        self.assertEqual(st.returncode, 1, st.stdout)
        self.assertIn("missing", st.stdout)
        self.assertIn(changed, st.stdout)

    def test_a_recording_command_leaves_it_missing(self) -> None:
        changed = self.lose()
        self.assertEqual(self.box.guide("name", "set", "Ann").returncode, 0)
        self.assertEqual(self.box.guide("level", "guided").returncode, 0)
        self.assert_still_missing(changed)

    def test_setup_leaves_it_missing(self) -> None:
        import importlib.util
        changed = self.lose()
        spec = importlib.util.spec_from_file_location("setup_2mod1", REPO_ROOT / "scripts" / "setup-2mod1.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        mod._record_watch(REPO_ROOT, ["overlay/2mod1.overlay.toml"])
        self.assert_still_missing(changed)

    def test_verify_install_cli_reports_missing(self) -> None:
        changed = self.lose()
        out = _verify(self.box)
        self.assertIn("state watch:", out)
        self.assertIn("missing", out)
        self.assertIn(changed, out)

    def test_damaged_copy_with_missing_baseline(self) -> None:
        self.lose()
        self.copy().write_text("{junk", encoding="utf-8")
        msg = self.start()
        self.assertNotIn("State watch started", msg)
        self.assertIn("missing", msg)
        self.assertIn("no copy", msg)
        self.assertFalse(self.box.watch.exists())

    def test_first_start_creates_the_copy(self) -> None:
        self.assertFalse(self.copy().exists())
        self.start()
        self.assertTrue(self.copy().exists())

    def test_both_lost_is_a_first_start_the_stated_limit(self) -> None:
        self.start()
        self.box.watch.unlink()
        self.copy().unlink()
        self.assertIn("State watch started", self.start())

    def test_copy_path_without_git_or_override(self) -> None:
        import tempfile as tf
        from lib import state_watch
        with tf.TemporaryDirectory() as d:
            env = os.environ.pop("TWOMOD1_STATE_WATCH", None)
            try:
                self.assertEqual(state_watch.copy_path(Path(d)), Path(d) / ".2mod1" / "2mod1_state_watch.json")
            finally:
                if env is not None:
                    os.environ["TWOMOD1_STATE_WATCH"] = env


BYPASSES = ["lesson list;evil", "lesson list>/tmp/x", "lesson show $(id)", "lesson show `id`", "lesson show *",
            "lesson list 1>/tmp/x", "lesson list &>/tmp/x", "lesson list 2>>/tmp/x", "lesson list < /etc/passwd",
            "lesson list <<EOF", "watch accept", "help less", "name forget", "lesson show {a,b}",
            "'lesson list; rm x'", "lesson show 'a;b'", "lesson list | sh", "lesson list & help"]
BYPASS_CMDS = ([f"python3 scripts/guide-user.py {b}" for b in BYPASSES]
               + ["PYTHONPATH=/tmp python3 scripts/guide-user.py lesson list",
                  "env python3 scripts/guide-user.py lesson list",
                  "python3 /tmp/scripts/guide-user.py lesson list",
                  "python3 scripts/guide-user.py/../evil.py lesson list"])


class TestReviewT2Bypasses(BoxCase):
    """T2: every probed bypass form keeps the consent ask and the INDEX_method read gate."""

    def test_consent_asks(self) -> None:
        cfg_box = Box("guided", NO_INDEX_GATE)
        self.addCleanup(cfg_box.close)
        for cmd in BYPASS_CMDS:
            with self.subTest(cmd=cmd):
                r = cfg_box.hard(bash(cmd))
                out = json.loads(r.stdout) if r.stdout.strip() else {}
                decision = out.get("hookSpecificOutput", {}).get("permissionDecision") or out.get("decision")
                self.assertIn(decision, ("ask", "block"), r.stdout)

    def test_read_gate_holds(self) -> None:
        from lib.consent import read_only_command
        for i, cmd in enumerate(BYPASS_CMDS):
            with self.subTest(cmd=cmd):
                self.assertFalse(read_only_command(cmd))
                transcript = self.box.base / f"g{i}.jsonl"
                transcript.write_text("", encoding="utf-8")
                r = self.box.hard({**bash(cmd, sid=f"g{i}"), "transcript_path": str(transcript)})
                self.assertNotEqual(r.returncode, 0, r.stdout)


class TestReviewT3Checker(unittest.TestCase):
    """T3: an uncached [output:] of a changing or odd call runs nothing; a citation covers only its section."""

    def test_no_subprocess_for_a_changing_output(self) -> None:
        from unittest import mock
        from lib import transcript_check
        with mock.patch.object(transcript_check.subprocess, "run", side_effect=AssertionError("ran")) as run:
            for cite in ("level off", "name set Alice", "lesson show $(id)", "pack install x", "watch accept"):
                with self.subTest(cite=cite):
                    found = transcript_check.check_reply(f"x `y` [output:{cite}].", [], REPO_ROOT)
                    self.assertTrue(any(f.startswith("UNKNOWN_SOURCE") for f in found), found)
            run.assert_not_called()

    def test_a_command_from_another_section_fails(self) -> None:
        from lib import transcript_check
        reply = ("Run `sudo /bin/bash \"/Library/Application Support/mac-posture/collect-admin.sh\" "
                 "\"$PWD/overlay/audits/mac-posture\"` [manual:packs/mac-posture/README.md#records-and-privacy].")
        found = transcript_check.check_reply(reply, [], REPO_ROOT)
        self.assertTrue(any(f.startswith("COMMAND_NOT_IN_SOURCE") for f in found), found)


class TestReviewC6T4LessHelp(unittest.TestCase):
    """C6: the cue comes whenever the user's words name a level. T4: persistence, agy parity, CLI output."""

    def box(self) -> Box:
        box = Box("guided", NO_INDEX_GATE, lessons=REPO_ROOT / "tests" / "fixtures" / "guidance_lessons")
        self.addCleanup(box.close)
        return box

    def claude(self, box: Box, prompt: str, sid: str) -> dict:
        r = box.emit("user_prompt_submit", "claude", {"session_id": sid, "prompt": prompt,
                                                     "hook_event_name": "UserPromptSubmit"})
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def agy(self, box: Box, prompt: str, sid: str, n: int = 0) -> str:
        r = box.emit("pre_invocation", "agy", {"conversationId": sid, "invocationNum": n, "lastUserInput": prompt})
        return r.stdout

    def test_restated_level_still_cues(self) -> None:
        box = self.box()
        box.profile.parent.mkdir(parents=True, exist_ok=True)
        box.profile.write_text(json.dumps({"help": {"level": "less", "source": "user"}}), encoding="utf-8")
        ctx = self.claude(box, "Less help, please.", "r1").get("hookSpecificOutput", {}).get("additionalContext", "")
        self.assertIn("do not run", ctx)
        self.assertNotIn("Help level set", json.dumps(self.claude(box, "Less help, please.", "r1")),
                         "no second line for the user")

    def test_level_persists_and_cli_shows_it(self) -> None:
        box = self.box()
        self.claude(box, "Less help, please.", "p1")
        self.assertEqual(box.prof()["help"]["level"], "less")
        out = box.guide("help").stdout
        self.assertIn("help level: less, auto is off in this version", out)

    def test_cli_positive_line_before_any_words(self) -> None:
        box = self.box()
        self.assertIn("help level: more, auto is off in this version", box.guide("help").stdout)
        self.assertIn("help level: more, auto is off in this version", box.guide("level").stdout)
        r = box.guide("help", "auto")
        self.assertEqual(r.returncode, 0, r.stderr)

    def test_agy_cue_and_repeat(self) -> None:
        box = self.box()
        first = self.agy(box, "Less help, please.", "a1")
        self.assertIn("already set", first)
        self.assertIn("do not run", first)
        second = self.agy(box, "Less help, please.", "a1")
        self.assertNotIn("Help level set", second)


class TestReviewT5DocsAndRouting(unittest.TestCase):
    """C4 and T5: no second upgrade recipe anywhere in the docs; exact counts; tour phrases end to end."""

    def docs(self) -> list[Path]:
        return [REPO_ROOT / "README.md"] + sorted((REPO_ROOT / "docs").rglob("*.md"))

    def test_every_upgrade_mention_gives_the_recipe_or_points_to_it(self) -> None:
        for path in self.docs():
            in_fence = False
            for n, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                if line.strip().startswith("```"):
                    in_fence = not in_fence
                    continue
                if in_fence or "git pull --ff-only origin main" not in line:
                    continue
                with self.subTest(where=f"{path.relative_to(REPO_ROOT)}:{n}"):
                    full = all(step in line for step in RECIPE)
                    self.assertTrue(full or "2.6" in line, line)
                    self.assertNotIn("setup-2mod1.py", line)

    def test_counts(self) -> None:
        n = len([p for p in (REPO_ROOT / "skills").iterdir() if (p / "SKILL.md").is_file()])
        scripts = len(list((REPO_ROOT / "scripts").glob("*.py")))
        ref = (REPO_ROOT / "docs" / "reference" / "05_skills_reference.md").read_text(encoding="utf-8")
        rows = [x for x in ref.split("## Optional overlay packs")[0].splitlines() if x.startswith("| `")]
        self.assertEqual(len(rows), n)
        index = (REPO_ROOT / "docs" / "reference" / "README.md").read_text(encoding="utf-8")
        self.assertIn(f"CLI Scripts Reference ({scripts} Tools)", index)
        ops = (REPO_ROOT / "docs" / "operations" / "02_installation_and_setup.md").read_text(encoding="utf-8")
        self.assertIn(f"(`{2 * n}` rendered files from `{n}` canonical skills)", ops)

    def offer(self, prompt: str) -> str:
        box = Box("guided", NO_INDEX_GATE, lessons=REPO_ROOT / "guidance" / "lessons")  # the shipped lessons
        self.addCleanup(box.close)
        box.profile.parent.mkdir(parents=True, exist_ok=True)
        box.profile.write_text(json.dumps({"lessons": {"first-session": {"state": "started"}}}), encoding="utf-8")
        r = box.emit("user_prompt_submit", "claude", {"session_id": "t5", "prompt": prompt,
                                                     "hook_event_name": "UserPromptSubmit"})
        return r.stdout

    def test_tour_routing_end_to_end(self) -> None:
        for prompt in ("Skip the tour for now. Where is [hard_stops] block_zsh_traps set?", "Skip tour."):
            with self.subTest(prompt=prompt):
                self.assertNotIn("lesson show first-session", self.offer(prompt))
        for prompt in ("Can you give me a tour?", "Give me the tour", "Let's take a tour"):
            with self.subTest(prompt=prompt):
                self.assertIn("lesson show first-session", self.offer(prompt))


class TestWhatCountsAsACommand(unittest.TestCase):
    """A substitution is a command; a common word used as prose is not; anything doubtful still is."""

    COMMANDS = ["$(id)", "<(id)", ">(tee x)", "`id`", "echo $(id)", "open the $(id)", "cat notes.txt",
                "open overlay/x", "open -a Safari", "source .env", "source venv", "echo hi", "env",
                "env python3 x", "export TOKEN=1", "cat the notes.txt", "cat a b", "open the file && rm x",
                "FOO=1 open the file", "open Safari"]
    PROSE = ["open", "source", "cat", "echo", "export", "defaults", "open the file", "open the file.",
             "source of truth", "cat the file", "<name>", "level [guided|standard]"]

    def test_commands(self) -> None:
        from lib.transcript_check import is_command
        for span in self.COMMANDS:
            with self.subTest(span=span):
                self.assertTrue(is_command(span))

    def test_prose(self) -> None:
        from lib.transcript_check import is_command
        for span in self.PROSE:
            with self.subTest(span=span):
                self.assertFalse(is_command(span))

    def test_prose_quoted_from_a_lesson_is_not_refused(self) -> None:
        from lib import transcript_check
        lesson = _lesson("You open the file; it is the source of truth.", [])
        reply = "Then `open the file`, the `source of truth` [lesson:fixture]."
        self.assertEqual(transcript_check.check_reply(reply, [lesson], REPO_ROOT), [])


class TestUnquotedTwoWordName(unittest.TestCase):
    """`guide-user.py` joins the words of a name, so the checker takes the unquoted form the lessons show."""

    def check(self, command: str) -> list[str]:
        from lib import transcript_check
        from lib.config import load_config
        from lib.curriculum import load_curriculum
        root, cfg, _ = load_config(REPO_ROOT)
        cfg = {**cfg, "guidance": {}}
        old = os.environ.pop("TWOMOD1_GUIDANCE_LESSONS", None)
        try:
            lessons = load_curriculum(root, cfg)
        finally:
            if old is not None:
                os.environ["TWOMOD1_GUIDANCE_LESSONS"] = old
        return transcript_check.check_reply(f"Run `{command}` [lesson:first-session].", lessons, REPO_ROOT)

    def test_two_words_pass(self) -> None:
        for name in ("Alice", "Alice Smith", "Mary-Jane Van Dyke", '"Alice Smith"'):
            with self.subTest(name=name):
                self.assertEqual(self.check(f"python3 scripts/guide-user.py name set {name}"), [])

    def test_shell_syntax_and_other_placeholders_stay_refused(self) -> None:
        for cmd in ("name set Alice; id", "name set Alice $(id)", "name set Alice <(id)", "name set O'Brien",
                    "name set Alice --help", "name set Alice 2", "lesson show first session"):
            with self.subTest(cmd=cmd):
                found = self.check(f"python3 scripts/guide-user.py {cmd}")
                self.assertTrue(any(f.startswith("COMMAND_NOT_IN_SOURCE") for f in found), found)


class TestHashAndProcessSubstitution(BoxCase):
    """A `#` inside a word does not start a comment in the shell, so nothing after it may be skipped; a process
    substitution is refused by its own check, wherever it sits."""

    HIDDEN = ["lesson list#;id", "lesson list#&&id", "lesson list#|sh", "lesson list#>/tmp/x",
              "lesson list#<(id)", "lesson list#>(id)", "lesson list#$(id)", "lesson list <(id)",
              "lesson list >(id)"]

    def test_consent_asks(self) -> None:
        box = Box("guided", NO_INDEX_GATE)
        self.addCleanup(box.close)
        for rest in self.HIDDEN:
            with self.subTest(rest=rest):
                r = box.hard(bash(f"python3 scripts/guide-user.py {rest}"))
                out = json.loads(r.stdout) if r.stdout.strip() else {}
                decision = out.get("hookSpecificOutput", {}).get("permissionDecision") or out.get("decision")
                self.assertIn(decision, ("ask", "block"), r.stdout)

    def test_not_read_only(self) -> None:
        from lib.consent import read_only_command
        for rest in self.HIDDEN:
            with self.subTest(rest=rest):
                self.assertFalse(read_only_command(f"python3 scripts/guide-user.py {rest}"))

    def test_the_substitution_check_itself(self) -> None:
        # Quoted, so the tokenizer keeps the text as one word: only the explicit check refuses it.
        from lib.consent import _chain_parts
        for word in ('"a<(id)"', '"a>(id)"'):
            with self.subTest(word=word):
                self.assertIsNone(_chain_parts(f"python3 scripts/guide-user.py lesson show {word}"))


class TestBaselineInOtherLayouts(BoxCase):
    """A git worktree (`.git` is a file), and a damaged baseline with and without a damaged copy."""

    def start(self) -> str:
        r = self.box.emit("session_start", "claude", {"session_id": "w1"})
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def hand_change(self) -> str:
        (self.box.overlay / "scripts").mkdir(exist_ok=True)
        (self.box.overlay / "scripts" / "hand.py").write_text("x", encoding="utf-8")
        return "overlay/scripts/hand.py"

    def test_a_worktree_keeps_the_copy_in_its_git_folder(self) -> None:
        from lib import state_watch
        os.environ.pop("TWOMOD1_STATE_WATCH")  # BoxCase restores the environment
        repo, tree = self.box.base / "repo", self.box.base / "tree"
        for args in (["init", "-q", str(repo)], ["-C", str(repo), "commit", "-q", "--allow-empty", "-m", "one"],
                     ["-C", str(repo), "worktree", "add", "-q", "--detach", str(tree)]):
            subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.invalid", *args], check=True,
                           capture_output=True)
        self.assertTrue((tree / ".git").is_file())
        state_watch.accept(tree, {})
        copy = state_watch.copy_path(tree)
        self.assertEqual(copy.parent.resolve(), (repo / ".git" / "worktrees" / "tree").resolve())
        self.assertTrue(copy.is_file())
        state_watch.baseline_path(tree).unlink()
        changed = self.hand_change()
        self.assertEqual(state_watch.check(tree, {}), ("missing", [changed]))

    def test_verify_install_cli_reports_a_damaged_baseline(self) -> None:
        self.start()
        self.box.watch.write_text("{junk", encoding="utf-8")
        changed = self.hand_change()
        out = _verify(self.box)
        self.assertIn("state watch:", out)
        self.assertIn("damaged", out)
        self.assertIn(changed, out)
        self.assertEqual(self.box.watch.read_text(encoding="utf-8"), "{junk")

    def test_damaged_copy_beside_a_damaged_baseline(self) -> None:
        from lib import state_watch
        self.start()
        copy = state_watch.copy_path(REPO_ROOT)
        self.box.watch.write_text("{junk", encoding="utf-8")
        copy.write_text("{other junk", encoding="utf-8")
        self.hand_change()
        msg = self.start()
        self.assertNotIn("State watch started", msg)
        self.assertIn("damaged", msg)
        self.assertIn("no copy", msg)
        st = self.box.guide("watch", "status")
        self.assertEqual(st.returncode, 1, st.stdout)
        self.assertIn("damaged", st.stdout)
        out = _verify(self.box)
        self.assertIn("damaged", out)
        self.assertIn("no copy", out)
        self.assertEqual(self.box.watch.read_text(encoding="utf-8"), "{junk", "no quiet re-baseline")
        self.assertEqual(copy.read_text(encoding="utf-8"), "{other junk", "the copy is not rewritten either")


class TestManualCiteForms(unittest.TestCase):
    """A manual cite without `#anchor` covers the whole file; a pack's other documents are not sources."""

    COLLECT = ("`sudo /bin/bash \"/Library/Application Support/mac-posture/collect-admin.sh\" "
               "\"$PWD/overlay/audits/mac-posture\"`")

    def check(self, reply: str) -> list[str]:
        from lib import transcript_check
        return transcript_check.check_reply(reply, [], REPO_ROOT)

    def test_no_anchor_reads_the_whole_file(self) -> None:
        self.assertEqual(self.check(f"Run {self.COLLECT} [manual:packs/mac-posture/README.md]."), [])

    def test_no_anchor_still_refuses_what_the_file_lacks(self) -> None:
        found = self.check("Run `rm -rf overlay` [manual:packs/mac-posture/README.md].")
        self.assertTrue(any(f.startswith("COMMAND_NOT_IN_SOURCE") for f in found), found)

    def test_another_pack_document_is_not_a_source(self) -> None:
        other = "packs/mac-posture/skills/audit-mac/SKILL.md"
        self.assertTrue((REPO_ROOT / other).is_file())
        for cite in (other, f"{other}#audit-mac"):
            with self.subTest(cite=cite):
                found = self.check(f"It is `audit-mac` [manual:{cite}].")
                self.assertTrue(any(f.startswith("NOT_A_SOURCE") for f in found), found)


if __name__ == "__main__":
    unittest.main()
