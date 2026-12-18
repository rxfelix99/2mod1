#!/usr/bin/env python3
# DTG: 202612180921 | STATUS: CURRENT
"""Overlay `[hard_stops]` lists add to the shipped defaults, and Antigravity gets exactly one decision.

A reader who sets `protected_paths = [".env"]` in the overlay must keep `overlay/WATCH.md` protected, and
can drop a default on purpose with `<list>_remove`. Under Antigravity an overlay pre_tool_use script that
prints output must not turn the answer into two documents (agy lets a call through on malformed output).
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
from lib.config import load_config  # noqa: E402

HARMLESS = {"command": "ls"}


def _agy_payload(name: str, args: dict) -> str:
    return json.dumps({"conversationId": "c-test", "hookEventName": "PreToolUse", "cwd": "/tmp/ws",
                       "toolCall": {"id": "call_1", "name": name, "args": args}})


class TestHardStopListMerge(unittest.TestCase):
    def _load(self, overlay_body: str) -> dict:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        shutil.copy(REPO_ROOT / "2mod1.toml", tmp / "2mod1.toml")
        (tmp / "overlay").mkdir()
        (tmp / "overlay" / "2mod1.overlay.toml").write_text(overlay_body, encoding="utf-8")
        old = os.environ.pop("TWOMOD1_OVERLAY", None)
        try:
            _, cfg, _ = load_config(tmp)
        finally:
            if old is not None:
                os.environ["TWOMOD1_OVERLAY"] = old
        return cfg["hard_stops"]

    def test_overlay_list_adds_to_default(self) -> None:
        hs = self._load('[hard_stops]\nprotected_paths = [".env"]\nbanned_mcp_args = ["x:y"]\n')
        self.assertIn("overlay/WATCH.md", hs["protected_paths"])
        self.assertIn(".env", hs["protected_paths"])
        self.assertEqual(hs["banned_mcp_args"], ["x:y"])
        self.assertGreaterEqual(len(hs["banned_bash_regex"]), 2)  # shipped defaults kept

    def test_duplicate_entry_appears_once(self) -> None:
        hs = self._load('[hard_stops]\nprotected_paths = ["overlay/WATCH.md", ".env"]\n')
        self.assertEqual(hs["protected_paths"].count("overlay/WATCH.md"), 1)

    def test_remove_key_drops_a_default_on_purpose(self) -> None:
        hs = self._load('[hard_stops]\nprotected_paths = [".env"]\nprotected_paths_remove = ["overlay/WATCH.md"]\n')
        self.assertNotIn("overlay/WATCH.md", hs["protected_paths"])
        self.assertIn(".env", hs["protected_paths"])
        self.assertIn("2mod1.toml", hs["protected_paths"], "the other defaults (D8, D19) stay")

    def test_scalars_still_replace(self) -> None:
        hs = self._load('[hard_stops]\nblock_ssh_osascript = false\n')
        self.assertIs(hs["block_ssh_osascript"], False)


class TestAgyOneDecision(unittest.TestCase):
    def _workspace(self, overlay_body: str, scripts: dict[str, str]) -> Path:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        ws = tmp / "ws"
        shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache", "overlay"))
        (ws / "overlay").mkdir()
        (ws / "overlay" / "2mod1.overlay.toml").write_text(overlay_body, encoding="utf-8")
        for name, body in scripts.items():
            (ws / "overlay" / name).write_text(body, encoding="utf-8")
        return ws

    def _run(self, ws: Path, payload: str) -> tuple[int, str]:
        hooks = json.loads((ws / ".agents" / "hooks.json").read_text(encoding="utf-8"))
        cmd = next(h["command"] for events in hooks.values() for ev, entries in events.items()
                   if ev == "PreToolUse" for e in entries for h in e["hooks"])
        env = {k: v for k, v in os.environ.items() if k != "TWOMOD1_OVERLAY"}
        proc = subprocess.run(cmd, shell=True, cwd=ws / ".agents", input=payload, capture_output=True, text=True, env=env)
        return proc.returncode, proc.stdout.strip()

    def test_overlay_added_path_and_default_both_denied(self) -> None:
        ws = self._workspace('[hard_stops]\nprotected_paths = [".env"]\n', {})
        for target in ("/tmp/ws/.env", "/tmp/ws/overlay/WATCH.md"):
            with self.subTest(target=target):
                _, out = self._run(ws, _agy_payload("write_file", {"Path": target, "Content": "x"}))
                self.assertEqual(json.loads(out).get("decision"), "deny")

    def test_noisy_overlay_script_cannot_break_the_ask(self) -> None:
        ws = self._workspace('[hooks]\npre_tool_use = ["overlay/noisy.py"]\n',
                             {"noisy.py": "print('hello from the overlay')\n"})
        rc, out = self._run(ws, _agy_payload("run_command", {"CommandLine": "date"}))
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out), {"decision": "ask"})  # one document, the core's ask

    def test_overlay_deny_is_the_single_decision(self) -> None:
        ws = self._workspace('[hooks]\npre_tool_use = ["overlay/no.py"]\n',
                             {"no.py": "import json\nprint(json.dumps({'decision': 'deny', 'reason': 'overlay says no'}))\n"})
        rc, out = self._run(ws, _agy_payload("run_command", {"CommandLine": "date"}))
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out), {"decision": "deny", "reason": "overlay says no"})

    def test_core_deny_is_the_single_decision_with_noisy_overlay(self) -> None:
        ws = self._workspace('[hooks]\npre_tool_use = ["overlay/noisy.py"]\n',
                             {"noisy.py": "print('hello from the overlay')\n"})
        rc, out = self._run(ws, _agy_payload("run_command", {"CommandLine": "echo = done"}))
        self.assertEqual(rc, 0)
        self.assertEqual(json.loads(out).get("decision"), "deny")


if __name__ == "__main__":
    unittest.main()
