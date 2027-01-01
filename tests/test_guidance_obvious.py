#!/usr/bin/env python3
# DTG: 202612291709 | STATUS: CURRENT
"""S5 of #2mod1_guided_mode: the switch is obvious (R5, D2, D14).

Written red first. Every command guided mode prints runs as printed from the repo root; setup turns guided mode on in
a new overlay only and names the first lesson; verify-install.py prints the live level at both levels; the session
start in guided mode names the off switch; the README, Volume I chapter 2 and the Volume II configuration reference
describe the setting.
"""
from __future__ import annotations

import json
import os
import re
import shlex
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

# A script named without its path does not run as printed.
SCRIPT_NAMES = sorted(p.name for p in (REPO_ROOT / "scripts").glob("*.py"))
BARE_RE = re.compile(r"(?<![\w/.-])(?:" + "|".join(map(re.escape, SCRIPT_NAMES)) + r")(?!\w)")
COMMAND_RE = re.compile(r"`(python3 scripts/guide-user\.py [^`]+)`")


def clean_env(**extra: str) -> dict:
    env = {k: v for k, v in os.environ.items() if not k.startswith("TWOMOD1_")}
    env["PYTHONHASHSEED"] = "0"
    env.update(extra)
    return env


def clone(base: Path) -> Path:
    ws = base / "2mod1"
    shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(
        ".git", "overlay", ".2mod1", "__pycache__", ".pytest_cache"))
    for gen in (ws / ".claude" / "skills", ws / ".agents" / "skills"):
        shutil.rmtree(gen, ignore_errors=True)
    subprocess.run(["git", "init", "-q", "-b", "main", str(ws)], check=True)
    return ws


def run(ws: Path, *args: str, **kw) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, *args], cwd=str(ws), capture_output=True, text=True,
                          env=clean_env(), **kw)


def overlay_toml(ws: Path) -> str:
    return (ws / "overlay" / "2mod1.overlay.toml").read_text(encoding="utf-8")


def catalogue() -> list[dict]:
    return json.loads((REPO_ROOT / "guidance" / "catalogue.json").read_text(encoding="utf-8"))


class TestPrintedCommandsRun(unittest.TestCase):
    def test_no_printed_command_lacks_its_path(self) -> None:
        from lib import guidance, state_watch
        for e in catalogue():
            out = guidance.render(e, kind="KIND", script="overlay-hook.py")
            self.assertIsNone(BARE_RE.search(out), f"{e['id']}: {out}")
        self.assertIsNone(BARE_RE.search(state_watch.report(["x"])))
        # Every string a script can print, in scripts/ and scripts/lib/, docstrings aside (B4): an AST walk, not
        # a line-prefix grep, so f-strings, single quotes and continuations are all seen.
        import ast
        for path in sorted((REPO_ROOT / "scripts").rglob("*.py")):
            tree = ast.parse(path.read_text(encoding="utf-8"))
            docs = {id(n.body[0].value) for n in ast.walk(tree)
                    if isinstance(n, (ast.Module, ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)) and n.body
                    and isinstance(n.body[0], ast.Expr) and isinstance(n.body[0].value, ast.Constant)}
            # A string that is only a file name is a path part or an argument, unless it is printed as it stands.
            printed = {id(a) for n in ast.walk(tree) if isinstance(n, ast.Call)
                       and getattr(n.func, "id", getattr(n.func, "attr", "")) in ("print", "write") for a in n.args}
            for n in ast.walk(tree):
                if isinstance(n, ast.Constant) and isinstance(n.value, str) and id(n) not in docs:
                    if n.value in SCRIPT_NAMES and id(n) not in printed:
                        continue
                    with self.subTest(script=path.name, line=n.lineno):
                        self.assertIsNone(BARE_RE.search(n.value), n.value)

    def test_no_lesson_names_a_script_without_its_path(self) -> None:
        for path in sorted((REPO_ROOT / "guidance" / "lessons").glob("*.md")):
            for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), 1):
                with self.subTest(lesson=path.name, line=number):
                    self.assertIsNone(BARE_RE.search(line), line)

    def test_every_hint_fits_its_limit_with_the_runnable_footer(self) -> None:
        from lib import guidance
        for e in catalogue():
            fill = (e.get("match") or {}).get("refusal") or "KIND"
            size = len(guidance.render(e, kind=str(fill), script="overlay-hook.py").encode())
            self.assertLessEqual(size, 600 if e["kind"] == "excerpt" else 400, e["id"])

    def test_the_printed_switch_runs_verbatim_both_ways(self) -> None:
        from lib import guidance
        with tempfile.TemporaryDirectory() as tmp:
            ws = clone(Path(tmp))
            self.assertEqual(run(ws, "scripts/setup-2mod1.py").returncode, 0)
            hint = guidance.render({"id": "topic.alpha", "text": "x"})
            off = [c for c in COMMAND_RE.findall(hint) if c.endswith("level off")]
            self.assertEqual(len(off), 1, hint)
            r = subprocess.run(shlex.split(off[0]), cwd=str(ws), capture_output=True, text=True, env=clean_env())
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('level = "standard"', overlay_toml(ws))
            shown = run(ws, "scripts/guide-user.py", "level").stdout
            back = re.search(r"change it: (python3 scripts/guide-user\.py level \w+)", shown).group(1)
            r = subprocess.run(shlex.split(back), cwd=str(ws), capture_output=True, text=True, env=clean_env())
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('level = "guided"', overlay_toml(ws))


class TestSetupAndVerify(unittest.TestCase):
    def setup(self, tmp: str, *args: str, overlay: str | None = None):
        ws = clone(Path(tmp))
        if overlay is not None:
            (ws / "overlay").mkdir()
            (ws / "overlay" / "2mod1.overlay.toml").write_text(overlay, encoding="utf-8")
        r = run(ws, "scripts/setup-2mod1.py", *args)
        self.assertEqual(r.returncode, 0, r.stderr)
        return ws, r

    def test_new_overlay_is_guided_and_names_the_first_lesson(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws, r = self.setup(tmp)
            self.assertIn('[guidance]\nlevel = "guided"\nhelp = "auto"\n', overlay_toml(ws))
            for needle in ("guidance: level=guided help=more, auto is off in this version", "python3 scripts/guide-user.py level standard",
                           "python3 scripts/guide-user.py help", 'claude "/guidance start"'):
                self.assertIn(needle, r.stdout)
            self.assertNotIn('agy -i "/guidance start"', r.stdout)

    def test_two_model_setup_names_both_launch_lines(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            _, r = self.setup(tmp, "--mode", "2mod")
            self.assertIn('claude "/guidance start"', r.stdout)
            self.assertIn('agy -i "/guidance start"', r.stdout)

    def test_example_overlay_on_a_new_install_is_guided(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws, _ = self.setup(tmp, "--with-example-overlay")
            self.assertIn('level = "guided"', overlay_toml(ws))

    def test_an_existing_overlay_stays_as_it_was(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws, r = self.setup(tmp, overlay='[workspace]\nmode = "1mod"\n')
            self.assertNotIn("[guidance]", overlay_toml(ws))
            self.assertIn("guidance: level=standard", r.stdout)
            self.assertIn("python3 scripts/guide-user.py level guided", r.stdout)
            self.assertNotIn("/guidance start", r.stdout)

    def test_verify_names_an_invalid_level(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws, _ = self.setup(tmp)
            p = ws / "overlay" / "2mod1.overlay.toml"
            p.write_text(p.read_text(encoding="utf-8").replace('level = "guided"', 'level = "chatty"'),
                         encoding="utf-8")
            r = run(ws, "scripts/verify-install.py")
            out = r.stdout + r.stderr
            for word in ("guided", "standard", "chatty"):
                self.assertIn(word, out)
            self.assertIn("guidance: level=standard", out)


class TestSessionStart(unittest.TestCase):
    def start(self, ws: Path) -> str:
        r = run(ws, "scripts/emit-guidance.py", "session_start", "--harness", "claude",
                input=json.dumps({"session_id": "s-banner", "hook_event_name": "SessionStart"}))
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout)["systemMessage"] if r.stdout.strip() else ""

    def test_the_banner_names_the_off_switch_before_and_after_the_first_session(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = clone(Path(tmp))
            run(ws, "scripts/setup-2mod1.py")
            first = self.start(ws)
            self.assertIn("`python3 scripts/guide-user.py level off`", first)
            self.assertIn("Say hello", first)
            run(ws, "scripts/guide-user.py", "lesson", "mark", "first-session", "done")
            later = self.start(ws)
            self.assertIn("`python3 scripts/guide-user.py level off`", later)
            self.assertIn("help: more, auto is off in this version", later)  # S7 F8
            self.assertNotIn("Say hello", later)

    def test_standard_is_silent(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = clone(Path(tmp))
            run(ws, "scripts/setup-2mod1.py")
            run(ws, "scripts/guide-user.py", "level", "off")
            self.assertEqual(self.start(ws), "")


class TestDocs(unittest.TestCase):
    def read(self, rel: str) -> str:
        return (REPO_ROOT / rel).read_text(encoding="utf-8")

    def test_readme_names_the_setting_before_the_first_session(self) -> None:
        readme = self.read("README.md")
        self.assertIn("Start a session from inside", readme, "the split anchor moved: this check would read it all")
        head = readme.split("Start a session from inside")[0]
        self.assertIn("guided mode", head.lower())
        for needle in ("python3 scripts/guide-user.py level off", "python3 scripts/guide-user.py level on",
                       "python3 scripts/guide-user.py help"):
            self.assertIn(needle, head)

    def test_manual_describes_the_setting(self) -> None:
        for rel in ("docs/operations/02_installation_and_setup.md",
                    "docs/reference/03_configuration_2mod1_toml.md"):
            text = self.read(rel)
            for needle in ("python3 scripts/guide-user.py level off", "python3 scripts/guide-user.py help",
                           "/guidance start"):
                self.assertIn(needle, text, f"{rel}: {needle}")
        ref = self.read("docs/reference/03_configuration_2mod1_toml.md")
        for key in ("guidance.level", "guidance.help", "guidance.max_hints_per_turn",
                    "guidance.max_hints_per_session"):
            self.assertIn(key, ref)


if __name__ == "__main__":
    unittest.main()
