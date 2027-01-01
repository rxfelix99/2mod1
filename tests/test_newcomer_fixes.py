#!/usr/bin/env python3
# DTG: 202612211849 | STATUS: CURRENT
"""Fixes from a fresh-install run: hook paths, advisory shape, overlay law stub, heredoc data, plan checkmarks."""
from __future__ import annotations

import importlib.util
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_script(name: str, mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, REPO_ROOT / "scripts" / name)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


HARD_STOPS = _load_script("check-hard-stops.py", "check_hard_stops_newcomer")
AUDIT = _load_script("audit-project.py", "audit_project_newcomer")
CFG = {"hard_stops": {"banned_bash_regex": [r"(^|\s)=+($|\s)"], "index_method_read_gate": False,
                      "block_unbounded_search": False, "block_ssh_osascript": False}}


class TestHookCommandsSurviveCd(unittest.TestCase):
    """A session that changes directory must not break its own hooks."""

    def test_every_claude_hook_command_runs_from_outside_the_repo(self) -> None:
        settings = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))
        payloads = {
            "SessionStart": {"hook_event_name": "SessionStart", "session_id": "t"},
            "UserPromptSubmit": {"hook_event_name": "UserPromptSubmit", "session_id": "t", "prompt": "hello"},
            "PreToolUse": {"hook_event_name": "PreToolUse", "session_id": "t", "tool_name": "Bash",
                           "tool_input": {"command": "date"}},
            "PostToolUse": {"hook_event_name": "PostToolUse", "session_id": "t", "tool_name": "Skill",
                            "tool_input": {"skill": "open-project"}},
            "UserPromptExpansion": {"hook_event_name": "UserPromptExpansion", "session_id": "t",
                                    "command_name": "open-project", "prompt": "x"},
        }
        with tempfile.TemporaryDirectory() as elsewhere:
            sys.path.insert(0, str(REPO_ROOT / "tests"))
            from guidance_isolation import isolated_env
            env = isolated_env(Path(elsewhere) / "iso", CLAUDE_PROJECT_DIR=str(REPO_ROOT))
            for event, groups in settings["hooks"].items():
                for group in groups:
                    for hook in group["hooks"]:
                        cmd = hook["command"]
                        self.assertIn("$CLAUDE_PROJECT_DIR", cmd, f"{event} hook uses a relative path: {cmd}")
                        payload = dict(payloads[event], cwd=elsewhere)
                        proc = subprocess.run(cmd, shell=True, cwd=elsewhere, env=env, input=json.dumps(payload),
                                              capture_output=True, text=True)
                        self.assertEqual(proc.returncode, 0, f"{event} from {elsewhere}: {proc.stdout}{proc.stderr}")


class TestAdvisoryCarriesEventName(unittest.TestCase):
    """Claude Code drops hookSpecificOutput that lacks hookEventName, and the advisory with it."""

    PAYLOAD = {"hook_event_name": "PreToolUse", "session_id": "t", "tool_name": "Write",
               "tool_input": {"file_path": "memory/feedback_example.md",
                              "content": "<!-- DTG: 202001010000 -->\n# Example\n"}}

    def _advisory(self, argv: list[str]) -> dict:
        with tempfile.TemporaryDirectory() as state:
            env = dict(os.environ, TWOMOD1_HOOK_STATE_DIR=state)
            proc = subprocess.run([sys.executable, *argv], cwd=str(REPO_ROOT), env=env,
                                  input=json.dumps(self.PAYLOAD), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        out = json.loads(proc.stdout)
        self.assertIn("DTG_HEADER_ADVISORY", out["hookSpecificOutput"]["additionalContext"])
        return out["hookSpecificOutput"]

    def test_hard_stops_advisory(self) -> None:
        hso = self._advisory([str(REPO_ROOT / "scripts" / "check-hard-stops.py")])
        self.assertEqual(hso.get("hookEventName"), "PreToolUse")

    def test_dtg_hook_advisory(self) -> None:
        hso = self._advisory([str(REPO_ROOT / "scripts" / "check-dtg-stamps.py"), "--hook"])
        self.assertEqual(hso.get("hookEventName"), "PreToolUse")


class TestOverlayLawStub(unittest.TestCase):
    def _workspace(self, tmp: str) -> Path:
        ws = Path(tmp) / "ws"
        shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(
            ".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills", "__pycache__", ".pytest_cache"))
        subprocess.run(["git", "init", "-q", "-b", "main", str(ws)], check=True)
        return ws

    def test_setup_writes_a_stub_with_a_sentinel_and_keeps_a_users_file(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = self._workspace(tmp)
            setup = [sys.executable, str(ws / "scripts" / "setup-2mod1.py"), "--mode", "1mod", "--harness", "claude"]
            proc = subprocess.run(setup, cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            law = ws / "overlay" / "OVERLAY_LAW.md"
            self.assertTrue(law.is_file(), "setup left overlay/OVERLAY_LAW.md absent")
            self.assertIn("SENTINEL-OVERLAY-", law.read_text(encoding="utf-8").strip().splitlines()[-1])
            law.write_text("# Mine\nLoad sentinel: SENTINEL-OVERLAY-mine\n", encoding="utf-8")
            proc = subprocess.run(setup, cwd=str(ws), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("SENTINEL-OVERLAY-mine", law.read_text(encoding="utf-8"))


class TestHeredocDataIsNotACommand(unittest.TestCase):
    def _ok(self, cmd: str) -> bool:
        return HARD_STOPS.check_payload({"tool_name": "Bash", "tool_input": {"command": cmd}}, CFG)[0]

    def test_code_in_a_heredoc_fed_to_python_passes(self) -> None:
        self.assertTrue(self._ok("python3 - <<'EOF'\nx = 1\nprint(x)\nEOF"))
        self.assertTrue(self._ok("cat > out.py <<EOF\ny = 2\nEOF\necho done"))

    def test_the_guard_still_holds_on_command_lines_and_shell_heredocs(self) -> None:
        self.assertFalse(self._ok("echo ===="))
        self.assertFalse(self._ok("python3 - <<'EOF'\nx = 1\nEOF\necho ="))
        self.assertFalse(self._ok("bash <<'EOF'\necho ====\nEOF"))
        self.assertFalse(self._ok("ssh host <<'EOF'\necho ====\nEOF"))


class TestPlanCheckmarkPosition(unittest.TestCase):
    def _findings(self, step_line: str) -> list[str]:
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            proj = root / "projects" / "p"
            proj.mkdir(parents=True)
            stamp = "<!-- DTG: 202601010000 -->\n"
            (proj / "_README_p.md").write_text(stamp + "# p\n**Goal:** g\n", encoding="utf-8")
            (proj / "p_plan.md").write_text(stamp + "# Plan\n" + step_line + "\n- S1. Next — **Run on:** A · Low\n",
                                            encoding="utf-8")
            (proj / "p_sbs.md").write_text(stamp + "# SBS\n", encoding="utf-8")
            (proj / "p_log.md").write_text(stamp + "# Log\n", encoding="utf-8")
            res = AUDIT.audit_one_project(root, {"paths": {"projects_dir": "projects", "memory_dir": "memory"}}, "p")
        return res["findings"]

    def test_checkmark_after_the_step_id_is_clean(self) -> None:
        self.assertEqual(self._findings("- S0. ✅ Done thing — **Run on:** A · Low"), [])

    def test_misplaced_checkmark_is_a_finding(self) -> None:
        for line in ("- S0 ✅. Done thing — **Run on:** A · Low",
                     "- ✅ S0. Done thing — **Run on:** A · Low",
                     "- S0. Done thing ✅ — **Run on:** A · Low",
                     "- S0. Done thing — **Run on:** A · Low ✅"):
            found = self._findings(line)
            self.assertTrue(any(f.startswith("PLAN_CHECKMARK_MISPLACED: S0") for f in found), f"{line!r}: {found}")


class ClonePinTests(unittest.TestCase):
    """Every documented clone names the same release tag, so a reader gets the published release."""

    CLONE = re.compile(r"git clone (?:--branch (v\d+\.\d+\.\d+) )?https://github\.com/rxfelix99/2mod1\.git")
    DOCS = ("README.md", "docs/operations/02_installation_and_setup.md")

    def test_every_documented_clone_pins_the_same_release_tag(self) -> None:
        tags = {}
        for rel in self.DOCS:
            found = self.CLONE.findall((REPO_ROOT / rel).read_text(encoding="utf-8"))
            self.assertTrue(found, f"{rel}: no clone command")
            for tag in found:
                self.assertTrue(tag, f"{rel}: clone without --branch <release tag>")
                tags.setdefault(tag, []).append(rel)
        self.assertEqual(len(tags), 1, f"clone tags differ: {tags}")


if __name__ == "__main__":
    unittest.main()


class TestNestedWorkspaceWarning(unittest.TestCase):
    """Claude Code loads CLAUDE.md from every parent folder; a workspace cloned inside another project inherits its law."""

    def test_parent_law_files_are_found_and_a_clean_parent_is_not(self) -> None:
        verify = _load_script("verify-install.py", "verify_install_nested")
        with tempfile.TemporaryDirectory() as td:
            outer = Path(td) / "outer"
            inner = outer / "work" / "2mod1"
            inner.mkdir(parents=True)
            self.assertEqual(verify.find_parent_law(inner), [])
            (outer / "CLAUDE.md").write_text("# other project\n", encoding="utf-8")
            (outer / "work" / ".claude").mkdir()
            (outer / "work" / ".claude" / "CLAUDE.md").write_text("# nested\n", encoding="utf-8")
            found = verify.find_parent_law(inner)
            self.assertEqual(sorted(p.name for p in found), ["CLAUDE.md", "CLAUDE.md"])
            self.assertEqual({str(p.parent) for p in found}, {str(outer.resolve()), str((outer / "work" / ".claude").resolve())})
            (outer / "AGENTS.md").write_text("# other law\n", encoding="utf-8")
            self.assertEqual(len(verify.find_parent_law(inner)), 3)

    def test_home_global_claude_md_is_not_a_nesting_warning(self) -> None:
        verify = _load_script("verify-install.py", "verify_install_home")
        with tempfile.TemporaryDirectory() as td:
            home = Path(td).resolve()
            (home / ".claude").mkdir()
            (home / ".claude" / "CLAUDE.md").write_text("# global\n", encoding="utf-8")
            inner = home / "2mod1"
            inner.mkdir()
            old = os.environ.get("HOME")
            os.environ["HOME"] = str(home)
            try:
                self.assertEqual(verify.find_parent_law(inner), [])
            finally:
                if old is None:
                    del os.environ["HOME"]
                else:
                    os.environ["HOME"] = old

    def test_report_carries_the_warning_without_failing(self) -> None:
        verify = _load_script("verify-install.py", "verify_install_nested2")
        report = verify.verify_workspace(REPO_ROOT)
        self.assertIn("warnings", report)
        self.assertIsInstance(report["warnings"], list)
