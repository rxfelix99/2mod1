#!/usr/bin/env python3
# DTG: 202612181653 | STATUS: CURRENT
"""Header-DTG traceability, ssh-osascript guard, peer-review named-file inlining, record shape, settings deny rules.

All dates are fixed in the past and "now" is pinned, so no test depends on the clock.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))


def _load_script(name: str, mod_name: str):
    spec = spec_from_file_location(mod_name, REPO_ROOT / "scripts" / name)
    assert spec and spec.loader
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


DTG = _load_script("check-dtg-stamps.py", "check_dtg_stamps_trace_test")
HARD_STOPS = _load_script("check-hard-stops.py", "check_hard_stops_trace_test")
PEER_REVIEW = _load_script("peer-review.py", "peer_review_trace_test")
MEMORY_BANKS = _load_script("check-memory-banks.py", "check_memory_banks_shape_test")

READ = "201901021530"   # a clock reading the agent saw
OTHER = "201901021545"  # a stamp nobody read
OLD = "201801010900"    # a stamp already on disk


def _transcript(tmp: Path, entries: list[tuple[str, str]]) -> str:
    """Write a minimal Claude Code transcript: one Bash tool_use + tool_result per (command, output)."""
    lines = []
    for i, (cmd, out) in enumerate(entries):
        tid = f"toolu_{i}"
        lines.append(json.dumps({"type": "assistant", "message": {"content": [
            {"type": "tool_use", "id": tid, "name": "Bash", "input": {"command": cmd}}]}}))
        lines.append(json.dumps({"type": "user", "message": {"content": [
            {"type": "tool_result", "tool_use_id": tid, "content": [{"type": "text", "text": out}]}]}}))
    p = tmp / "transcript.jsonl"
    p.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return str(p)


class TestHeaderDtgTrace(unittest.TestCase):
    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.tmp = Path(self._tmp.name)
        self._old_env = os.environ.get("TWOMOD1_DTG_STATE_DIR")
        os.environ["TWOMOD1_DTG_STATE_DIR"] = str(self.tmp / "state")
        self.with_reading = _transcript(self.tmp, [("date +%Y%m%d%H%M", f"{READ}\n")])

    def tearDown(self) -> None:
        if self._old_env is None:
            os.environ.pop("TWOMOD1_DTG_STATE_DIR", None)
        else:
            os.environ["TWOMOD1_DTG_STATE_DIR"] = self._old_env
        self._tmp.cleanup()

    def _write(self, stamp: str, path: str = "scripts/x.py") -> dict:
        return {"file_path": path, "content": f"#!/usr/bin/env python3\n# DTG: {stamp} | STATUS: CURRENT\n"}

    def test_traced_stamp_allowed_untraced_denied(self) -> None:
        self.assertIsNone(DTG.check_header_dtg_trace("Write", self._write(READ), "s1", self.with_reading))
        msg = DTG.check_header_dtg_trace("Write", self._write(OTHER), "s1", self.with_reading)
        self.assertIn("UNTRACED_HEADER_DTG_DENIED", msg or "")
        self.assertIn(OTHER, msg or "")

    def test_transcript_without_reading_denies(self) -> None:
        empty = _transcript(self.tmp, [("ls", "a.py\n")])
        self.assertIsNotNone(DTG.check_header_dtg_trace("Write", self._write(READ), "s1", empty))

    def test_non_date_output_is_not_a_reading(self) -> None:
        t = _transcript(self.tmp, [(f"head -2 scripts/x.py", f"# DTG: {OTHER} | STATUS: CURRENT\n")])
        self.assertIsNotNone(DTG.check_header_dtg_trace("Write", self._write(OTHER), "s1", t))

    def test_no_source_stays_silent(self) -> None:
        self.assertIsNone(DTG.check_header_dtg_trace("Write", self._write(OTHER), "", ""))

    def test_clock_read_in_same_command_allowed(self) -> None:
        cmd = f"D=$(date +%Y%m%d%H%M); printf '# DTG: {OTHER}\\n' > scripts/x.sh"
        self.assertIsNone(DTG.check_header_dtg_trace("Bash", {"command": cmd}, "s1", self.with_reading))

    def test_edit_keeps_old_stamp_and_judges_new(self) -> None:
        ti = {"file_path": "x.md", "old_string": f"<!-- DTG: {OLD} -->", "new_string": f"<!-- DTG: {READ} -->"}
        self.assertIsNone(DTG.check_header_dtg_trace("Edit", ti, "s1", self.with_reading))
        ti["new_string"] = f"<!-- DTG: {OTHER} -->"
        self.assertIsNotNone(DTG.check_header_dtg_trace("Edit", ti, "s1", self.with_reading))

    def test_bash_sed_swap_keeps_disk_stamp(self) -> None:
        f = self.tmp / "y.py"
        f.write_text(f"#!/usr/bin/env python3\n# DTG: {OLD} | STATUS: CURRENT\n", encoding="utf-8")
        ok = f"sed -i '' 's/# DTG: {OLD}/# DTG: {READ}/' y.py"
        bad = f"sed -i '' 's/# DTG: {OLD}/# DTG: {OTHER}/' y.py"
        self.assertIsNone(DTG.check_header_dtg_trace("Bash", {"command": ok}, "s1", self.with_reading, str(self.tmp)))
        self.assertIsNotNone(DTG.check_header_dtg_trace("Bash", {"command": bad}, "s1", self.with_reading, str(self.tmp)))

    def test_scope_header_region_and_extensions(self) -> None:
        body = "<!-- DTG: %s -->\n" % READ + "line\n" * 20 + f"# DTG: {OTHER} | STATUS: CURRENT\n"
        self.assertIsNone(DTG.check_header_dtg_trace("Write", {"file_path": "doc.md", "content": body}, "s1", self.with_reading))
        self.assertIsNone(DTG.check_header_dtg_trace("Write", self._write(OTHER, "notes.txt"), "s1", self.with_reading))

    def test_state_file_reading_pinned_now(self) -> None:
        now = datetime(2019, 1, 2, 15, 30)
        DTG.record_date_reading("Bash", {"command": "date +%Y%m%d%H%M"}, "s2", now=now)
        self.assertEqual(DTG.state_readings("s2"), {READ, "201901021531"})
        self.assertIsNone(DTG.check_header_dtg_trace("Write", self._write(READ), "s2", ""))
        self.assertIsNotNone(DTG.check_header_dtg_trace("Write", self._write(OTHER), "s2", ""))
        DTG.record_date_reading("Bash", {"command": "date +%Y%m%d%H%M"}, "", now=now)
        self.assertIsNone(DTG.state_readings(""))

    def test_hard_stops_wiring_and_switch(self) -> None:
        payload = {"tool_name": "Write", "tool_input": self._write(OTHER), "session_id": "s1",
                   "transcript_path": self.with_reading}
        ok, msg, _ = HARD_STOPS.check_payload(payload, {"hard_stops": {}})
        self.assertFalse(ok)
        self.assertIn("UNTRACED_HEADER_DTG_DENIED", msg)
        ok, _, _ = HARD_STOPS.check_payload(payload, {"hard_stops": {"trace_header_dtg": False}})
        self.assertTrue(ok)


class TestSshOsascript(unittest.TestCase):
    DENY = [
        "ssh host osascript -e 'tell app \"Finder\" to name'",
        "ssh -o ConnectTimeout=5 admin@host \"osascript -e 1\"",
        "timeout 10 ssh host osascript -e 1",
        "cd /tmp && ssh host /usr/bin/osascript -l JavaScript -e 1",
        "ssh host <<'EOF'\nosascript -e 1\nEOF",
    ]
    ALLOW = [
        "osascript -e 'display notification \"done\"'",
        "ssh host launchctl list",
        "grep -n osascript notes.md; ssh host uptime",
        "echo ssh osascript",
    ]

    def test_deny(self) -> None:
        for cmd in self.DENY:
            with self.subTest(cmd=cmd):
                ok, msg, _ = HARD_STOPS.check_payload({"tool_name": "Bash", "tool_input": {"command": cmd}}, {"hard_stops": {}})
                self.assertFalse(ok)
                self.assertIn("SSH_OSASCRIPT_DENIED", msg)

    def test_allow(self) -> None:
        for cmd in self.ALLOW:
            with self.subTest(cmd=cmd):
                ok, _, _ = HARD_STOPS.check_payload({"tool_name": "Bash", "tool_input": {"command": cmd}}, {"hard_stops": {}})
                self.assertTrue(ok)

    def test_switch_off(self) -> None:
        ok, _, _ = HARD_STOPS.check_payload(
            {"tool_name": "Bash", "tool_input": {"command": self.DENY[0]}}, {"hard_stops": {"block_ssh_osascript": False}})
        self.assertTrue(ok)


class TestPeerReviewNamedFiles(unittest.TestCase):
    def test_sensitive_reason(self) -> None:
        for p in [".env", ".env.local", "home/.ssh/config", "certs/server.pem", "id_ed25519", "api_key.txt",
                  "conf/secrets/db.toml", "deploy_token"]:
            with self.subTest(p=p):
                self.assertIsNotNone(PEER_REVIEW.sensitive_reason(Path(p)))
        for p in ["scripts/peer-review.py", "docs/token_budget.md", "README.md"]:
            with self.subTest(p=p):
                self.assertIsNone(PEER_REVIEW.sensitive_reason(Path(p)))

    def test_inline_skip_refuse(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d) / "ws"
            (root / "scripts").mkdir(parents=True)
            (root / "scripts" / "a.py").write_text("print('a')\n", encoding="utf-8")
            (root / "big.md").write_text("x" * (PEER_REVIEW.NAMED_FILE_MAX_BYTES + 1), encoding="utf-8")
            outside = Path(d) / "outside.md"
            outside.write_text("o\n", encoding="utf-8")
            (root / ".env").write_text("K=V\n", encoding="utf-8")
            text = f"See `scripts/a.py:3`, big.md, {outside}, and missing.md."
            inlined, skipped, refused, missing = PEER_REVIEW.inline_named_files(text, root, (root.resolve(),))
            self.assertEqual([n for n, _ in inlined], ["scripts/a.py"])
            self.assertEqual(sorted(n for n, _ in skipped), sorted(["big.md", str(outside), "missing.md"]))
            self.assertEqual(refused, [])
            self.assertEqual(missing, [])  # a bare name is prose, never refused; it is listed as not inlined
            _, _, refused, _ = PEER_REVIEW.inline_named_files("Also read .env please.", root, (root.resolve(),))
            self.assertEqual([n for n, _ in refused], [".env"])
            rendered = PEER_REVIEW.render_named_files(inlined, skipped)
            self.assertIn("print('a')", rendered)
            self.assertIn("NOT INLINED", rendered)

    def test_fence_outgrows_body(self) -> None:
        self.assertEqual(PEER_REVIEW.fence_for("plain"), "```")
        self.assertEqual(PEER_REVIEW.fence_for("````inner````"), "`````")

    def test_cli_refuses_before_model_call(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            env_file = Path(d) / ".env"
            env_file.write_text("K=V\n", encoding="utf-8")
            art = Path(d) / "artifact.md"
            art.write_text(f"Check {env_file} for the setting.\n", encoding="utf-8")
            proc = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "peer-review.py"), str(art),
                                   "--topic", "t", "--dry-run"], cwd=str(REPO_ROOT), capture_output=True, text=True)
            self.assertEqual(proc.returncode, PEER_REVIEW.NAMED_FILE_REFUSED_RC, proc.stderr)
            self.assertIn("NAMED_FILE_REFUSED", proc.stderr)
            art.write_text("Review scripts/watch.py please.\n" + "Context line for the reviewer.\n" * 8, encoding="utf-8")
            proc = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "peer-review.py"), str(art),
                                   "--topic", "t", "--dry-run"], cwd=str(REPO_ROOT), capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("inlined=['scripts/watch.py']", proc.stdout)


class TestRecordShapeAndSettings(unittest.TestCase):
    def test_shape_warnings(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            m = Path(d)
            (m / "small.md").write_text("# s\n", encoding="utf-8")
            (m / "big_no_current.md").write_text("# Title\n" + "x" * 300, encoding="utf-8")
            (m / "big_ok.md").write_text("## Current\nnow\n## History\n" + "x" * 300, encoding="utf-8")
            (m / "big_fat_current.md").write_text("## Current\n" + "y" * 200 + "\n## History\n", encoding="utf-8")
            (m / "INDEX_x.md").write_text("z" * 400, encoding="utf-8")
            warns = MEMORY_BANKS.shape_warnings(m, big=100, current=50)
            self.assertEqual(len(warns), 2, warns)
            self.assertTrue(any("big_no_current.md" in w and "no leading" in w for w in warns))
            self.assertTrue(any("big_fat_current.md" in w for w in warns))

    def test_settings_deny_credential_reads(self) -> None:
        deny = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text())["permissions"]["deny"]
        for rule in ("Read(./.env)", "Read(~/.ssh/**)", "Read(~/.claude.json)"):
            self.assertIn(rule, deny)
        self.assertFalse(any(r.startswith("Bash(") for r in json.loads(
            (REPO_ROOT / ".claude" / "settings.json").read_text())["permissions"].get("allow", [])))


if __name__ == "__main__":
    unittest.main()
