#!/usr/bin/env python3
# DTG: 202612111346 | STATUS: CURRENT
"""Unbounded search guard, INDEX_method read gate, ISO offset stamps, SUPERSEDED memory records.

Each guard is fed inputs it must refuse and inputs it must pass; hook state goes to a temporary
directory, so no test depends on, or leaves, state from another run.
"""
from __future__ import annotations

import json
import os
import shutil
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from lib import hook_gates  # noqa: E402


def _load_script(name: str, mod_name: str):
    spec = spec_from_file_location(mod_name, REPO_ROOT / "scripts" / name)
    assert spec and spec.loader
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DTG = _load_script("check-dtg-stamps.py", "check_dtg_stamps_gates_test")
HARD_STOPS = _load_script("check-hard-stops.py", "check_hard_stops_gates_test")
RETRIEVE = _load_script("retrieve-prompt-memories.py", "retrieve_prompt_memories_gates_test")

HOME = os.path.expanduser("~")


class TestUnboundedSearch(unittest.TestCase):
    DENY = [
        ("grep -rn token ~", None),
        ("grep -R token $HOME", None),
        ("grep -rn token .", HOME),
        ("grep -rn token", HOME),
        ("cd ~ && grep -rn token .", "/tmp"),
        ("rg token /", None),
        ("rg -n token", HOME),
        ("sudo find / -name '*.log'", None),
        ("find /Volumes -name x", None),
        ("timeout 30 grep -r --color=never token /Users", None),
        ("ls; grep -rl 'a b' ~/", None),
    ]
    ALLOW = [
        ("grep -rn token ~/project/src", None),
        ("grep -rn --include='*.py' token ~", None),
        ("grep -n token ~/notes.md", None),
        ("rg --max-depth 2 token ~", None),
        ("rg -d 2 token /", None),
        ("rg token ~/project", None),
        ("cat log | rg token", HOME),
        ("ps aux | grep -r token", HOME),
        ("find / -maxdepth 2 -name x", None),
        ("find . -name x", "/tmp/project"),
        ("grep -rn token .", "/tmp/project"),
        ("grep -rn token $DIR", None),
        ("echo grep -r token ~", None),
        ("python3 - <<'EOF'\ngrep -r token ~\nEOF", None),
    ]

    def test_deny(self) -> None:
        for cmd, cwd in self.DENY:
            with self.subTest(cmd=cmd):
                self.assertIn("UNBOUNDED_SEARCH_DENIED", hook_gates.unbounded_search_trap(cmd, cwd) or "")

    def test_allow(self) -> None:
        for cmd, cwd in self.ALLOW:
            with self.subTest(cmd=cmd):
                self.assertIsNone(hook_gates.unbounded_search_trap(cmd, cwd))

    def test_extra_root(self) -> None:
        self.assertIsNone(hook_gates.unbounded_search_trap("grep -rn x /data/big", None))
        self.assertIn("UNBOUNDED_SEARCH_DENIED",
                      hook_gates.unbounded_search_trap("grep -rn x /data/big", None, ["/data/big"]) or "")

    def test_hook_wiring_and_switch(self) -> None:
        payload = {"tool_name": "Bash", "tool_input": {"command": "grep -rn token ~"}}
        ok, msg, _ = HARD_STOPS.check_payload(payload, {"hard_stops": {"index_method_read_gate": False}})
        self.assertFalse(ok)
        self.assertIn("UNBOUNDED_SEARCH_DENIED", msg)
        ok, _, _ = HARD_STOPS.check_payload(
            payload, {"hard_stops": {"index_method_read_gate": False, "block_unbounded_search": False}})
        self.assertTrue(ok)


class TestIndexReadGate(unittest.TestCase):
    def setUp(self) -> None:
        self.tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, self.tmp, True)
        self.index = self.tmp / "INDEX_method.md"
        self.index.write_text("# Method\n- one\n- two\n", encoding="utf-8")
        old = os.environ.get("TWOMOD1_HOOK_STATE_DIR")
        os.environ["TWOMOD1_HOOK_STATE_DIR"] = str(self.tmp / "state")
        self.addCleanup(lambda: os.environ.pop("TWOMOD1_HOOK_STATE_DIR", None) if old is None
                        else os.environ.__setitem__("TWOMOD1_HOOK_STATE_DIR", old))
        self.transcript = self.tmp / "t.jsonl"
        self.transcript.write_text(json.dumps({"type": "user", "message": "hi"}) + "\n", encoding="utf-8")

    def _gate(self, tool: str, ti: dict, sid: str = "s1", agy: bool = False, transcript: str | None = None):
        tp = str(self.transcript) if transcript is None else transcript
        return hook_gates.index_read_gate(tool, ti, sid, tp, self.index, agy)

    def test_changing_calls_denied_before_read(self) -> None:
        for tool, ti in [("Bash", {"command": "ls"}), ("Write", {"file_path": "/x", "content": ""}),
                         ("Bash", {"command": "date; rm x"}), ("mcp__srv__create_item", {})]:
            with self.subTest(tool=tool, ti=ti):
                self.assertIn("INDEX_METHOD_READ_GATE", self._gate(tool, ti) or "")

    def test_reads_and_exempt_commands_pass(self) -> None:
        for tool, ti in [("Read", {"file_path": "/x"}), ("Grep", {"pattern": "x"}),
                         ("Bash", {"command": "date +%Y%m%d%H%M"}), ("Bash", {"command": "git -C repo status"}),
                         ("mcp__srv__get_item", {})]:
            with self.subTest(tool=tool, ti=ti):
                self.assertIsNone(self._gate(tool, ti))

    def test_date_set_is_not_exempt(self) -> None:
        self.assertIn("INDEX_METHOD_READ_GATE", self._gate("Bash", {"command": "date -s 1200"}) or "")

    def test_full_read_opens_partial_does_not(self) -> None:
        hook_gates.observe_index_read("Read", {"file_path": str(self.index), "offset": 2}, "s1", self.index)
        self.assertIsNotNone(self._gate("Bash", {"command": "ls"}))
        hook_gates.observe_index_read("Read", {"file_path": str(self.index), "limit": 1}, "s1", self.index)
        self.assertIsNotNone(self._gate("Bash", {"command": "ls"}))
        hook_gates.observe_index_read("Read", {"file_path": str(self.index)}, "s1", self.index)
        self.assertIsNone(self._gate("Bash", {"command": "ls"}))
        self.assertIsNotNone(self._gate("Bash", {"command": "ls"}, sid="s2"))  # per session

    def test_agy_view_file_range(self) -> None:
        hook_gates.observe_index_read("view_file", {"AbsolutePath": str(self.index), "StartLine": 1, "EndLine": 2},
                                      "c1", self.index)
        self.assertIsNotNone(self._gate("run_command", {"CommandLine": "ls"}, sid="c1", agy=True))
        hook_gates.observe_index_read("view_file", {"AbsolutePath": str(self.index)}, "c1", self.index)
        self.assertIsNone(self._gate("run_command", {"CommandLine": "ls"}, sid="c1", agy=True))

    def test_transcript_full_read_opens(self) -> None:
        rec = {"toolUseResult": {"type": "text", "file": {"filePath": str(self.index), "startLine": 1,
                                                          "numLines": 3, "totalLines": 3}}}
        self.transcript.write_text(json.dumps(rec) + "\n", encoding="utf-8")
        self.assertIsNone(self._gate("Bash", {"command": "ls"}))
        rec["toolUseResult"]["file"]["numLines"] = 2
        self.transcript.write_text(json.dumps(rec) + "\n", encoding="utf-8")
        self.assertIsNotNone(self._gate("Bash", {"command": "ls"}))

    def test_silent_when_it_cannot_judge(self) -> None:
        self.assertIsNone(self._gate("Bash", {"command": "ls"}, sid=""))
        self.assertIsNone(self._gate("Bash", {"command": "ls"}, transcript=""))  # Claude Code, no transcript
        self.index.unlink()
        self.assertIsNone(self._gate("Bash", {"command": "ls"}))


class TestIsoOffsetStamps(unittest.TestCase):
    def test_offset_converted_to_local(self) -> None:
        utc = datetime(2019, 1, 2, 20, 30, tzinfo=timezone.utc)
        want = utc.astimezone().replace(tzinfo=None)
        self.assertEqual(DTG.extract_stamps("modified: 2019-01-02T20:30:00+00:00")[0][1], want)
        self.assertEqual(DTG.extract_stamps("at 2019-01-02T12:30-0800")[0][1],
                         datetime(2019, 1, 2, 20, 30, tzinfo=timezone.utc).astimezone().replace(tzinfo=None))

    def test_range_and_impossible_offset_kept_as_written(self) -> None:
        self.assertEqual(DTG.extract_stamps("meet 2019-01-02 10:00-11:00"),
                         [("2019-01-02 10:00", datetime(2019, 1, 2, 10, 0))])
        self.assertEqual(DTG.extract_stamps("2019-01-02T10:00+99:00")[0][1], datetime(2019, 1, 2, 10, 0))

    def test_utc_stamp_for_now_is_not_future(self) -> None:
        now = datetime.now().replace(second=0, microsecond=0)
        utc_now = datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:00+00:00")
        ti = {"file_path": "/tmp/n.md", "content": f"modified: {utc_now}\n"}
        self.assertIsNone(DTG.check_future_dtg_deny("Write", ti, now=now + timedelta(minutes=1)))
        later = (datetime.now(timezone.utc) + timedelta(hours=3)).strftime("%Y-%m-%dT%H:%M:00+00:00")
        ti = {"file_path": "/tmp/n.md", "content": f"modified: {later}\n"}
        self.assertIn("FUTURE_DTG_DENIED", DTG.check_future_dtg_deny("Write", ti, now=now) or "")


class TestSupersededRecords(unittest.TestCase):
    def test_superseded_opening_skipped_mid_text_kept(self) -> None:
        tmp = Path(tempfile.mkdtemp())
        self.addCleanup(shutil.rmtree, tmp, True)
        (tmp / "feedback_dead.md").write_text('---\ndescription: "SUPERSEDED 2019-01-02 old mirror rule"\n---\n')
        (tmp / "feedback_labelled.md").write_text('---\ndescription: "mirror rule"\n---\n')
        (tmp / "feedback_partial.md").write_text('---\ndescription: "mirror rule, old framing superseded"\n---\n')
        (tmp / "INDEX_x.md").write_text(
            "# X\n"
            "- [Dead](feedback_dead.md) — mirror ruleset authority\n"
            "- [Labelled](feedback_labelled.md) — SUPERSEDED mirror ruleset\n"
            "- [Partial](feedback_partial.md) — mirror ruleset, partly superseded\n",
            encoding="utf-8",
        )
        names = {r["name"] for r in RETRIEVE.parse_index_records(tmp)}
        self.assertEqual(names, {"feedback_partial"})


if __name__ == "__main__":
    unittest.main()
