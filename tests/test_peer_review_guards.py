#!/usr/bin/env python3
# DTG: 202612181653 | STATUS: CURRENT
"""peer-review.py guards: an empty or near-empty artifact is refused before any model call, and the
Antigravity reviewer runs under a --settings deny list covering every tool namespace (MCP included)."""
from __future__ import annotations

import contextlib
import io
import json
import os
import signal
import subprocess
import sys
import tempfile
import time
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))


def _load_script(name: str, mod_name: str):
    spec = spec_from_file_location(mod_name, REPO_ROOT / "scripts" / name)
    assert spec and spec.loader
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


PEER_REVIEW = _load_script("peer-review.py", "peer_review_guards")
EVERY_NAMESPACE = ["command(*)", "write_file(*)", "read_file(*)", "mcp(*)", "read_url(*)", "execute_url(*)",
                   "download_url(*)"]


def _run(art: Path, *extra: str) -> subprocess.CompletedProcess:
    return subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "peer-review.py"), str(art), "--topic", "t",
                           "--dry-run", *extra], cwd=str(REPO_ROOT), capture_output=True, text=True)


class TestArtifactFloor(unittest.TestCase):
    def test_refuses_empty_and_tiny(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            art = Path(d) / "artifact.md"
            for body in ["", "\n\n  \n", "diff --git a/x b/x\n", " " * 500 + "short" + "\n" * 300]:
                with self.subTest(body=body[:20]):
                    art.write_text(body, encoding="utf-8")
                    proc = _run(art)
                    self.assertEqual(proc.returncode, PEER_REVIEW.ARTIFACT_TOO_SMALL_RC, proc.stdout + proc.stderr)
                    self.assertIn("ARTIFACT_TOO_SMALL", proc.stderr)
                    self.assertNotIn("DRY_RUN", proc.stdout)

    def test_floor_boundary(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            art = Path(d) / "artifact.md"
            floor = PEER_REVIEW.ARTIFACT_MIN_BYTES
            art.write_text("\n" + "a" * (floor - 1) + "\n", encoding="utf-8")
            self.assertEqual(_run(art).returncode, PEER_REVIEW.ARTIFACT_TOO_SMALL_RC)
            art.write_text("\n" + "a" * floor + "\n", encoding="utf-8")
            proc = _run(art)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            # bytes, not characters: 100 two-byte characters reach a 200 B floor
            art.write_text("é" * (floor // 2), encoding="utf-8")
            self.assertEqual(_run(art).returncode, 0)

    def test_credential_refusal_still_wins(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            env_file = Path(d) / ".env"
            env_file.write_text("K=V\n", encoding="utf-8")
            art = Path(d) / "artifact.md"
            art.write_text(f"Check {env_file}.\n", encoding="utf-8")
            self.assertEqual(_run(art).returncode, PEER_REVIEW.NAMED_FILE_REFUSED_RC)


class TestAgyDenyList(unittest.TestCase):
    def test_settings_cover_every_namespace(self) -> None:
        deny = json.loads(PEER_REVIEW.AGY_DENY_SETTINGS)["permissions"]["deny"]
        self.assertEqual(sorted(deny), sorted(EVERY_NAMESPACE))

    def test_agy_command_shape(self) -> None:
        cmd = PEER_REVIEW.peer_command("agy", "some-model", "PROMPT")
        self.assertEqual(cmd[0], "agy")
        self.assertIn("--settings", cmd)
        self.assertEqual(cmd[cmd.index("--settings") + 1], PEER_REVIEW.AGY_DENY_SETTINGS)
        self.assertEqual(cmd[-2:], ["-p", "PROMPT"])  # flags first, -p last
        self.assertEqual(cmd[cmd.index("--mode") + 1], "plan")

    def test_claude_command_unchanged(self) -> None:
        cmd = PEER_REVIEW.peer_command("claude", "opus", "PROMPT")
        self.assertEqual(cmd, ["claude", "-p", "--model", "opus", "--tools", "", "--permission-mode", "plan", "PROMPT"])

    def test_dry_run_shows_deny_list(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            art = Path(d) / "artifact.md"
            art.write_text("Please review this plan.\n" * 20, encoding="utf-8")
            proc = _run(art, "--direction", "b_to_a")
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("--settings", proc.stdout)
            self.assertIn("mcp(*)", proc.stdout)


PAD = "Review the plan below in full and say what you verified.\n" * 6


class TestNamedFileMissing(unittest.TestCase):
    def _art(self, d: str, line: str) -> Path:
        art = Path(d) / "artifact.md"
        art.write_text(line + "\n" + PAD, encoding="utf-8")
        return art

    def test_missing_named_file_refused_before_model(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            art = self._art(d, "Check scripts/no_such_reviewed_file.py before approving.")
            proc = _run(art)
            self.assertEqual(proc.returncode, PEER_REVIEW.NAMED_FILE_MISSING_RC, proc.stdout + proc.stderr)
            self.assertIn("NAMED_FILE_MISSING: scripts/no_such_reviewed_file.py", proc.stderr)
            self.assertNotIn("DRY_RUN", proc.stdout)

    def test_missing_doc_path_with_extension_refused(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            proc = _run(self._art(d, "See docs/reference/nope_not_here.md for the flags."))
            self.assertEqual(proc.returncode, PEER_REVIEW.NAMED_FILE_MISSING_RC, proc.stdout + proc.stderr)

    def test_existing_named_file_is_inlined_not_refused(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            proc = _run(self._art(d, "Check scripts/peer-review.py before approving."))
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertIn("inlined=['scripts/peer-review.py']", proc.stdout)

    def test_prose_urls_and_dotless_words_are_not_missing(self) -> None:
        prose = ("Compare pass/fail and AI/web-egress; see https://example.com/docs/guide.md, "
                 "e.g. node.js, v1.2, the .txt convention, and Dr. Smith's notes.")
        with tempfile.TemporaryDirectory() as d:
            proc = _run(self._art(d, prose))
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn("NAMED_FILE_MISSING", proc.stderr)

    def test_missing_outside_workspace_is_not_refused(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            proc = _run(self._art(d, "Read /nonexistent_for_test_dir/sub/file.md first."))
            self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
            self.assertNotIn("NAMED_FILE_MISSING", proc.stderr)

    def test_clear_path_rule_table(self) -> None:
        roots = (REPO_ROOT.resolve(),)
        cases = {
            "docs/reference/nope_not_here.md": True,   # known extension, existing first segment
            "scripts/nope_not_here": False,             # extensionless slash phrase: never refused
            "pass/fail": False,                         # prose slash: no such directory
            "AI/web-egress": False,
            "e.g": False,
            "node.js": False,                           # js is not a reviewed-artifact extension
            ".txt": False,                              # a dotfile-like word, not a file name
            "https://example.com/a.md": False,
            "www.example.com/a.md": False,              # a www. host, not a path
            "./scripts/nope.py": True,                  # relative, parent scripts/ exists
            "docs/reference": False,                    # existing directory, no extension
            "scripts/hooks": False,                     # prose slash, extensionless
            "skills/packs": False,                      # extensionless slash phrase
            "console.log": False,                       # bare name, no slash
            "script.sh": False,                         # bare name, no slash
            "2mod1.overlay.toml": False,                # bare name, no slash
            "memory/missing.md": True,                  # positive: memory/ exists, file does not
            "nope_dir/missing.md": False,               # parent directory does not exist
        }
        for tok, want in cases.items():
            with self.subTest(tok=tok):
                _, _, _, missing = PEER_REVIEW.inline_named_files(f"Look at {tok} now.", REPO_ROOT, roots)
                self.assertEqual(bool(missing), want, missing)


class TestClearPathMissRules(unittest.TestCase):
    """is_clear_path_miss called directly: each rule on its own, with a root that has one directory and one
    existing directory whose name ends in a known extension."""

    def test_each_rule(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            root = Path(d).resolve()
            (root / "scripts").mkdir()
            (root / "dir" / "box.txt").mkdir(parents=True)
            (root / "www.example.com").mkdir()                  # the parent exists: only the www. rule can refuse
            cases = {
                "www.example.com/a.md": False,                  # www. prefix: a host, not a path
                "http://x.example/a.md": False,                 # URL
                "https://example.com/a.md": False,              # URL
                "./scripts/nope.py": True,                      # relative, parent scripts/ exists
                "scripts/nope.py": True,
                "dir/box.txt": False,                           # exists (as a directory)
                "nope_dir/missing.md": False,                   # parent directory does not exist
                "/usr/bin/no_such_thing_for_test.md": False,    # parent exists, but outside the roots
                "scripts/hooks": False,                         # extensionless
                "script.sh": False,                             # no slash
            }
            for tok, want in cases.items():
                with self.subTest(tok=tok):
                    self.assertEqual(PEER_REVIEW.is_clear_path_miss(tok, root, (root,)), want)


class TestReviewerTimeout(unittest.TestCase):
    def test_formula_is_base_plus_per_kb_capped(self) -> None:
        base, per_kb, cap = PEER_REVIEW.TIMEOUT_BASE_S, PEER_REVIEW.TIMEOUT_PER_KB_S, PEER_REVIEW.TIMEOUT_MAX_S
        self.assertEqual(PEER_REVIEW.reviewer_timeout(0), base)
        self.assertEqual(PEER_REVIEW.reviewer_timeout(1), base + per_kb)      # a started KB counts
        self.assertEqual(PEER_REVIEW.reviewer_timeout(50 * 1024), base + 50 * per_kb)
        self.assertEqual(PEER_REVIEW.reviewer_timeout(10**9), cap)
        sizes = [0, 1024, 50_000, 200_000, 2_000_000]
        values = [PEER_REVIEW.reviewer_timeout(s) for s in sizes]
        self.assertEqual(values, sorted(values))

    def test_help_documents_flag_and_formula(self) -> None:
        proc = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "peer-review.py"), "--help"],
                              cwd=str(REPO_ROOT), capture_output=True, text=True)
        self.assertEqual(proc.returncode, 0, proc.stderr)
        self.assertIn("--timeout", proc.stdout)
        self.assertIn("300", proc.stdout)
        self.assertIn("12", proc.stdout)
        self.assertIn("per KB", proc.stdout)

    def test_normal_reviewer_return(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            rc, out, _, timed = PEER_REVIEW.run_reviewer([sys.executable, "-c", "print('ok')"], Path(d), 20)
        self.assertEqual((rc, out.strip(), timed), (0, "ok", False))

    def test_timeout_kills_the_whole_process_group(self) -> None:
        code = (
            "import subprocess, sys, time\n"
            "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(30)'])\n"
            "open(sys.argv[1], 'w').write(str(p.pid))\n"
            "time.sleep(30)\n"
        )
        with tempfile.TemporaryDirectory() as d:
            pidfile = Path(d) / "grandchild.pid"
            t0 = time.monotonic()
            rc, _, _, timed = PEER_REVIEW.run_reviewer([sys.executable, "-c", code, str(pidfile)], Path(d), 3)
            elapsed = time.monotonic() - t0
            self.assertTrue(timed)
            self.assertLess(elapsed, 25)
            pid = int(pidfile.read_text())
            try:
                self.assertTrue(_gone_within(pid, 5), "grandchild survived the timeout kill")
            finally:
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:
                    pass

    def test_timeout_sigkill_step_stops_a_sigterm_ignoring_reviewer(self) -> None:
        code = (
            "import os, signal, sys, time\n"
            "signal.signal(signal.SIGTERM, signal.SIG_IGN)\n"
            "open(sys.argv[1], 'w').write(str(os.getpid()))\n"
            "time.sleep(30)\n"
        )
        with tempfile.TemporaryDirectory() as d:
            pidfile = Path(d) / "reviewer.pid"
            try:
                rc, _, _, timed = PEER_REVIEW.run_reviewer([sys.executable, "-c", code, str(pidfile)], Path(d), 1)
                pid = int(pidfile.read_text())
                self.assertTrue(timed)
                self.assertTrue(_gone_within(pid, 3), "SIGTERM-ignoring reviewer survived the SIGKILL step")
            finally:
                if pidfile.exists():
                    try:
                        os.kill(int(pidfile.read_text()), signal.SIGKILL)
                    except OSError:
                        pass

    def test_detached_grandchild_holding_pipes_cannot_hang_the_run(self) -> None:
        code = (
            "import subprocess, sys, time\n"
            "p = subprocess.Popen([sys.executable, '-c', 'import time; time.sleep(10)'], start_new_session=True)\n"
            "open(sys.argv[1], 'w').write(str(p.pid))\n"
            "time.sleep(30)\n"
        )
        with tempfile.TemporaryDirectory() as d:
            pidfile = Path(d) / "grandchild.pid"
            try:
                t0 = time.monotonic()
                timed = PEER_REVIEW.run_reviewer([sys.executable, "-c", code, str(pidfile)], Path(d), 1)[3]
                elapsed = time.monotonic() - t0
                self.assertTrue(timed)
                self.assertLess(elapsed, 1 + PEER_REVIEW.KILL_GRACE_S + 2.5, f"run blocked for {elapsed:.1f} s")
            finally:
                if pidfile.exists():
                    try:
                        os.kill(int(pidfile.read_text()), signal.SIGKILL)
                    except OSError:
                        pass

    def test_nonfinite_or_nonpositive_timeout_is_a_usage_error(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            art = Path(d) / "artifact.md"
            art.write_text(PAD, encoding="utf-8")
            for value in ["nan", "inf", "-inf", "0", "-5"]:
                with self.subTest(timeout=value):
                    proc = _run(art, f"--timeout={value}")
                    self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                    self.assertNotIn("DRY_RUN", proc.stdout)

    def test_main_timeout_exit_code_and_stderr(self) -> None:
        cfg = {"workspace": {"mode": "2mod"}, "agents": {"exec_b_default_model": "opus"},
               "paths": {"memory_dir": "overlay/memory", "reviews_dir": "overlay/reviews"}}
        with tempfile.TemporaryDirectory() as d:
            bindir = Path(d) / "bin"
            bindir.mkdir()
            fake = bindir / "claude"
            fake.write_text("#!/bin/sh\nsleep 30\n", encoding="utf-8")
            fake.chmod(0o755)
            art = self._art_file(Path(d))
            err = io.StringIO()
            with mock.patch.object(PEER_REVIEW, "load_config", return_value=(REPO_ROOT, cfg, None)), \
                    mock.patch.dict(os.environ, {"PATH": f"{bindir}{os.pathsep}{os.environ['PATH']}"}), \
                    contextlib.redirect_stderr(err):
                rc = PEER_REVIEW.main([str(art), "--topic", "t", "--direction", "a_to_b", "--timeout", "2"])
        self.assertEqual(rc, PEER_REVIEW.REVIEWER_TIMEOUT_RC, err.getvalue())
        self.assertIn("PEER_REVIEW_TIMEOUT:", err.getvalue())

    def _art_file(self, d: Path) -> Path:
        art = d / "artifact.md"
        art.write_text("Review this plan step by step.\n" * 12, encoding="utf-8")
        return art


def _gone_within(pid: int, seconds: float) -> bool:
    end = time.monotonic() + seconds
    while time.monotonic() < end:
        try:
            os.kill(pid, 0)
        except ProcessLookupError:
            return True
        except PermissionError:
            return False
        time.sleep(0.1)
    return False


if __name__ == "__main__":
    unittest.main()
