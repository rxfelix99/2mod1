#!/usr/bin/env python3
# DTG: 202612111345 | STATUS: CURRENT
"""Antigravity (agy) hook contract: the shipped hooks must load, run from .agents/, and print a decision.

agy rejects a whole hooks.json if any PreInvocation entry is not flat, runs each command with the
working directory set to the folder holding hooks.json, sends `toolCall: {name, args}`, and blocks a
call only when the hook prints `{"decision": "deny"}` (exit codes and other output fail open).
"""
from __future__ import annotations

import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
HOOKS_JSON = REPO_ROOT / ".agents" / "hooks.json"


def _agy_payload(name: str, args: dict) -> str:
    return json.dumps({
        "conversationId": "c-test",
        "hookEventName": "PreToolUse",
        "cwd": "/tmp/ws",
        "toolCall": {"id": "call_1", "name": name, "args": args},
    })


class TestAgyHookContract(unittest.TestCase):
    def setUp(self) -> None:
        self.hooks = json.loads(HOOKS_JSON.read_text(encoding="utf-8"))

    def _entries(self):
        for named, events in self.hooks.items():
            for event, entries in events.items():
                for entry in entries:
                    yield named, event, entry

    def test_flat_events_have_command(self) -> None:
        for named, event, entry in self._entries():
            if event in ("PreToolUse", "PostToolUse"):
                self.assertIn("matcher", entry, f"{named}.{event}")
                for h in entry["hooks"]:
                    self.assertIn("command", h, f"{named}.{event}")
            else:
                self.assertIn("command", entry, f"{named}.{event} must be flat (agy rejects the whole file)")

    def test_commands_resolve_from_agents_dir(self) -> None:
        for named, event, entry in self._entries():
            for h in entry.get("hooks", [entry]):
                script = next(w for w in h["command"].split() if w.endswith(".py"))
                self.assertTrue((HOOKS_JSON.parent / script).resolve().is_file(),
                                f"{named}.{event}: {script} not found from .agents/")

    def _run_from_agents_dir(self, payload: str) -> tuple[int, dict]:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        ws = tmp / "ws"
        shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "__pycache__", ".pytest_cache"))
        cmd = next(h["command"] for _, ev, e in self._entries() if ev == "PreToolUse" for h in e["hooks"])
        proc = subprocess.run(cmd, shell=True, cwd=ws / ".agents", input=payload, capture_output=True, text=True)
        out = proc.stdout.strip()
        return proc.returncode, (json.loads(out) if out else {})

    def test_agy_write_to_watch_marker_is_denied(self) -> None:
        for name, key in [("write_file", "Path"), ("write_to_file", "TargetFile"), ("replace_file_content", "TargetFile")]:
            with self.subTest(tool=name):
                _, out = self._run_from_agents_dir(_agy_payload(name, {key: "/tmp/ws/overlay/WATCH.md", "Content": "x"}))
                self.assertEqual(out.get("decision"), "deny")
                self.assertIn("PROTECTED_PATH_DENIED", out.get("reason", ""))

    def test_agy_banned_bash_is_denied(self) -> None:
        _, out = self._run_from_agents_dir(_agy_payload("run_command", {"CommandLine": "echo = done"}))
        self.assertEqual(out.get("decision"), "deny")

    def test_agy_harmless_call_is_neutral_ask(self) -> None:
        rc, out = self._run_from_agents_dir(_agy_payload("run_command", {"CommandLine": "date"}))
        self.assertEqual(rc, 0)
        self.assertEqual(out, {"decision": "ask"})  # never "allow": that would bypass the allow-list


if __name__ == "__main__":
    unittest.main()
