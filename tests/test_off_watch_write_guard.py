#!/usr/bin/env python3
# DTG: 202612281343 | STATUS: CURRENT
"""Off-watch write guard: in 2mod mode a file-tool write to shared memory or law needs the watch.

Every case runs the real hook in a copied workspace, so the marker, mode and paths are the test's own.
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
CODE = "OFF_WATCH_WRITE_DENIED"
ENV = {k: v for k, v in os.environ.items() if not k.startswith("TWOMOD1_")}


class TestOffWatchWriteGuard(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.tmp = Path(tempfile.mkdtemp()).resolve()
        cls.ws = cls.tmp / "ws"
        shutil.copytree(REPO_ROOT, cls.ws, ignore=shutil.ignore_patterns(
            ".git", "__pycache__", ".pytest_cache", "overlay", "tmp", ".2mod1"))
        (cls.ws / "overlay" / "memory").mkdir(parents=True)
        (cls.ws / "overlay" / "memory" / "INDEX_method.md").write_text("# Index\n", encoding="utf-8")

    @classmethod
    def tearDownClass(cls) -> None:
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self) -> None:
        self.configure()
        self.watch("Solon")

    def configure(self, mode: str = "2mod", hard_stops: str = "", agents: str = "") -> None:
        (self.ws / "overlay" / "2mod1.overlay.toml").write_text(
            f'[workspace]\nmode = "{mode}"\n\n[agents]\n{agents}\n[paths]\nmemory_dir = "overlay/memory"\n\n'
            f"[hard_stops]\nindex_method_read_gate = false\n{hard_stops}\n", encoding="utf-8")

    def watch(self, *names: str) -> None:
        body = "".join(f"**On watch: {n}**\n" for n in names)
        (self.ws / "overlay" / "WATCH.md").write_text("# Watch State\n\n" + body, encoding="utf-8")

    def run_hook(self, harness: str, path: str, tool: str = "", cwd: str = "") -> str:
        """Return the refusal text, or an empty string when the call passes."""
        if harness == "agy":
            payload = {"conversationId": "c", "cwd": cwd or str(self.ws),
                       "toolCall": {"name": tool or "write_to_file", "args": {"TargetFile": path, "CodeContent": "x"}}}
        else:
            payload = {"session_id": "s", "cwd": cwd or str(self.ws), "tool_name": tool or "Write",
                       "tool_input": {"file_path": path, "content": "x"}}
        proc = subprocess.run([sys.executable, str(self.ws / "scripts" / "check-hard-stops.py")], cwd=self.ws,
                              input=json.dumps(payload), capture_output=True, text=True, env=ENV)
        out = json.loads(proc.stdout) if proc.stdout.strip().startswith("{") else {}
        self.note = str((out.get("hookSpecificOutput") or {}).get("additionalContext") or out.get("reason") or "")
        denied = out.get("decision") in ("deny", "block")
        if harness == "claude":
            self.assertEqual(proc.returncode, 2 if denied else 0, proc.stdout + proc.stderr)
        return str(out.get("reason") or "denied") if denied else ""

    def shared(self) -> list[str]:
        return [str(self.ws / p) for p in (
            "overlay/memory/feedback_x.md", "overlay/memory/sub/new.md", "AGENTS.md",
            ".agents/rules/roleplay_law.md", "overlay/OVERLAY_LAW.md", "scripts/../overlay/memory/x.md")]

    def test_off_watch_exec_is_refused_in_both_harnesses(self) -> None:
        for on_watch, writer in (("Solon", "claude"), ("Scipio", "agy")):
            self.watch(on_watch)
            for path in self.shared():
                with self.subTest(writer=writer, path=path):
                    reason = self.run_hook(writer, path)
                    self.assertIn(CODE, reason)
                    self.assertIn(on_watch, reason)

    def test_every_write_tool_is_covered(self) -> None:
        for writer, on_watch, tools in (("claude", "Solon", ("Edit", "Write", "MultiEdit")),
                                        ("agy", "Scipio", ("write_to_file", "replace_file_content",
                                                           "multi_replace_file_content", "edit_file", "write_file"))):
            self.watch(on_watch)
            for tool in tools:
                with self.subTest(tool=tool):
                    self.assertIn(CODE, self.run_hook(writer, self.shared()[0], tool))

    def test_nobody_writes_between_the_relief_steps(self) -> None:
        for marker in ("none", "off"):
            self.watch(marker)
            for writer in ("claude", "agy"):
                for path in self.shared():
                    with self.subTest(marker=marker, writer=writer, path=path):
                        reason = self.run_hook(writer, path)
                        self.assertIn(CODE, reason)
                        self.assertIn("nobody is on watch", reason)

    def test_linked_and_case_variant_names_are_covered(self) -> None:
        target = self.ws / "docs" / "linked_rule.md"
        target.write_text("x", encoding="utf-8")
        link = self.ws / ".agents" / "rules" / "linked.md"
        link.symlink_to(target)
        self.addCleanup(target.unlink)
        self.addCleanup(link.unlink)
        alias = self.tmp / "alias"
        alias.symlink_to(self.ws)
        self.addCleanup(alias.unlink)
        outside = self.tmp / "notes.md"
        outside.symlink_to(self.ws / "AGENTS.md")
        self.addCleanup(outside.unlink)
        for path in (link, outside, self.ws / ".agents/rules/RULE.MD", self.ws / "agents.md", self.ws / "Overlay/Memory/x.md",
                     alias / ".agents/rules/linked.md", alias / "AGENTS.md"):
            with self.subTest(path=str(path)):
                self.assertIn(CODE, self.run_hook("claude", str(path)))

    def test_a_broken_watch_module_passes_but_tells_the_model(self) -> None:
        module = self.ws / "scripts" / "watch.py"
        good = module.read_text(encoding="utf-8")
        self.addCleanup(module.write_text, good, "utf-8")
        module.write_text("raise RuntimeError('broken')\n", encoding="utf-8")
        for writer in ("claude", "agy"):
            with self.subTest(writer):
                self.assertEqual(self.run_hook(writer, self.shared()[0]), "")
                self.assertIn("OFF_WATCH_NOT_CHECKED", self.note)

    def test_on_watch_exec_passes(self) -> None:
        for on_watch, writer in (("Scipio", "claude"), ("Solon", "agy"), ("exec_b", "claude")):
            self.watch(on_watch)
            for path in self.shared():
                with self.subTest(on_watch=on_watch, writer=writer, path=path):
                    self.assertEqual(self.run_hook(writer, path), "")

    def test_own_files_and_near_names_pass_off_watch(self) -> None:
        for path in ("overlay/personality/exec_b.md", "CLAUDE.md", "tmp/job/AGENTS.md", "reviews/AGENTS.md",
                     "overlay/memory_old/x.md", "skills/remember-session/SKILL.md", "docs/x.md"):
            with self.subTest(path=path):
                self.assertEqual(self.run_hook("claude", str(self.ws / path)), "")

    def test_one_model_mode_and_the_switch_turn_it_off(self) -> None:
        path = self.shared()[0]
        self.assertIn(CODE, self.run_hook("claude", path))  # the same call is refused before either change
        self.configure(mode="1mod")
        self.assertEqual(self.run_hook("claude", path), "")
        self.configure(hard_stops="block_off_watch_writes = false")
        self.assertEqual(self.run_hook("claude", path), "")

    def test_relative_path_and_symlink_resolve(self) -> None:
        self.assertIn(CODE, self.run_hook("claude", "x.md", cwd=str(self.ws / "overlay" / "memory")))
        self.assertIn(CODE, self.run_hook("claude", "AGENTS.md"))
        self.assertEqual(self.run_hook("claude", "AGENTS.md", cwd=str(self.ws / "docs")), "")
        link = self.tmp / "bank"
        link.symlink_to(self.ws / "overlay" / "memory")
        self.addCleanup(link.unlink)
        self.assertIn(CODE, self.run_hook("claude", str(link / "x.md")))

    def test_custom_agent_names_and_harness_swap(self) -> None:
        self.configure(agents='exec_a_name = "Ada"\nexec_b_name = "Bo"\nexec_a_harness = "claude"\n'
                              'exec_b_harness = "agy"\n')
        self.watch("Ada")
        self.assertEqual(self.run_hook("claude", self.shared()[0]), "")
        self.assertIn(CODE, self.run_hook("agy", self.shared()[0]))

    def test_unknown_state_passes_and_says_so(self) -> None:
        path = self.shared()[0]
        for label, names in (("no marker", ()), ("two markers", ("Solon", "Scipio")), ("unknown name", ("Nobody",))):
            self.watch(*names)
            with self.subTest(label):
                self.assertEqual(self.run_hook("claude", path), "")
                self.assertIn("OFF_WATCH_NOT_CHECKED", self.note)
        self.watch("Solon")
        for a, b in (("claude", "claude"), ("other", "claude"), ("agy", "other")):
            self.configure(agents=f'exec_a_harness = "{a}"\nexec_b_harness = "{b}"\n')
            with self.subTest(harnesses=(a, b)):
                self.assertEqual(self.run_hook("claude", path), "")
                self.assertIn("OFF_WATCH_NOT_CHECKED", self.note)


if __name__ == "__main__":
    unittest.main()
