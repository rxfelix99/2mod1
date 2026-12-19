#!/usr/bin/env python3
# DTG: 202612181653 | STATUS: CURRENT
from __future__ import annotations

import json
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
from importlib.util import module_from_spec, spec_from_file_location  # noqa: E402


def _load_script(name: str, mod_name: str):
    spec = spec_from_file_location(mod_name, REPO_ROOT / "scripts" / name)
    assert spec and spec.loader
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


HARD_STOPS = _load_script("check-hard-stops.py", "check_hard_stops_mod_local")
PEER_REVIEW = _load_script("peer-review.py", "peer_review_mod_local")
from lib import zsh_traps as ZSH_TRAPS  # noqa: E402


class TestHooksAndHardStops(unittest.TestCase):
    FUTURE_12 = "2099" + "01011200"
    FUTURE_ISO = "2099" + "-01-01T12:00:00-08:00"
    FUTURE_UTC = "2099" + "-01-01T12:00:00Z"

    def _run_hard_stops(self, tool_name: str, tool_input: dict, cfg_override: dict | None = None) -> tuple[int, str]:
        if cfg_override is not None:
            ok, msg, adv = HARD_STOPS.check_payload({"tool_name": tool_name, "tool_input": tool_input}, cfg_override)
            if not ok:
                return 2, json.dumps({"decision": "block", "reason": msg})
            if adv:
                return 0, json.dumps({"hookSpecificOutput": {"additionalContext": adv}})
            return 0, ""
        payload = json.dumps({"tool_name": tool_name, "tool_input": tool_input})
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "check-hard-stops.py")],
            input=payload,
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        return proc.returncode, proc.stdout.strip()

    def test_protected_paths_blocks_watch_marker_direct_edits(self) -> None:
        for tool_name, ti in [
            ("Write", {"file_path": "/tmp/ws/overlay/WATCH.md", "content": "**On watch: Solon**\n"}),
            ("Edit", {"file_path": "overlay/WATCH.md", "old_string": "none", "new_string": "Solon"}),
            ("write_file", {"Path": "/tmp/ws/overlay/WATCH.md", "Content": "x"}),
            ("edit_file", {"Path": "overlay/WATCH.md", "Target": "none", "Replacement": "Solon"}),
        ]:
            with self.subTest(tool=tool_name):
                rc, out = self._run_hard_stops(tool_name, ti)
                self.assertEqual(rc, 2, out)
                self.assertIn("PROTECTED_PATH_DENIED", out)

    def test_protected_read_paths_disabled_by_default_and_blocks_when_configured(self) -> None:
        rc_default, _ = self._run_hard_stops("Read", {"file_path": ".env"})
        self.assertEqual(rc_default, 0)

        cfg = {"hard_stops": {"protected_paths": ["overlay/WATCH.md"], "protected_read_paths": [".env", "secrets/"], "banned_bash_regex": [], "banned_mcp_args": []}}
        for tool_name, ti in [
            ("Read", {"file_path": "/repo/.env"}),
            ("Grep", {"path": "/repo/secrets/keys", "pattern": "KEY"}),
            ("Glob", {"path": "/repo/secrets", "pattern": "*"}),
            ("read_file", {"TargetFile": "/repo/.env"}),
            ("view_file", {"Path": "/repo/secrets/token.txt"}),
            ("grep_search", {"SearchPath": "/repo/secrets", "Query": "tok"}),
            ("find_by_name", {"SearchDirectory": "/repo/secrets", "Pattern": "*"}),
            ("list_dir", {"DirectoryPath": "/repo/secrets"}),
            ("Bash", {"command": "cat /repo/.env"}),
            ("run_command", {"CommandLine": "grep -n KEY /repo/secrets/a"}),
        ]:
            with self.subTest(tool=tool_name):
                rc, out = self._run_hard_stops(tool_name, ti, cfg_override=cfg)
                self.assertEqual(rc, 2, out)
                self.assertIn("PROTECTED_READ_PATH_DENIED", out)

    def test_future_dtg_denied_and_past_or_utc_allowed(self) -> None:
        for tool_name, ti in [
            ("Write", {"file_path": "/tmp/a.md", "content": f"<!-- DTG: {self.FUTURE_12} -->\n"}),
            ("Edit", {"file_path": "/tmp/a.md", "old_string": "x", "new_string": self.FUTURE_ISO}),
            ("MultiEdit", {"file_path": "/tmp/a.md", "edits": [{"old_string": "a", "new_string": self.FUTURE_12}]}),
            ("Bash", {"command": f"echo {self.FUTURE_12}"}),
            ("write_file", {"Path": "/tmp/a.md", "Content": self.FUTURE_12}),
            ("run_command", {"CommandLine": f"git commit -m '{self.FUTURE_12}'"}),
        ]:
            with self.subTest(tool=tool_name):
                rc, out = self._run_hard_stops(tool_name, ti)
                self.assertEqual(rc, 2, out)
                self.assertIn("FUTURE_DTG_DENIED", out)

        for tool_name, ti in [
            ("Edit", {"file_path": "/tmp/a.md", "old_string": f"DTG: {self.FUTURE_12}", "new_string": f"DTG: {self.FUTURE_12}\nok"}),
            ("Write", {"file_path": "/tmp/a.md", "content": f"utc: {self.FUTURE_UTC}\npast: 202611011200\n"}),
        ]:
            with self.subTest(allowed=tool_name):
                rc, out = self._run_hard_stops(tool_name, ti)
                self.assertEqual(rc, 0, out)

    def test_header_dtg_advisory_with_and_without_date(self) -> None:
        rc_adv, out_adv = self._run_hard_stops(
            "Bash",
            {"command": "echo '<!-- DTG: 202611201200 -->' >> overlay/memory/feedback_x.md"},
        )
        self.assertEqual(rc_adv, 0)
        self.assertIn("DTG_HEADER_ADVISORY", out_adv)

        rc_ok, out_ok = self._run_hard_stops(
            "Bash",
            {"command": "DTG=$(date +%Y%m%d%H%M) && echo '<!-- DTG: 202611201200 -->' >> overlay/memory/feedback_x.md"},
        )
        self.assertEqual(rc_ok, 0)
        self.assertEqual(out_ok, "")

    def test_close_project_step_boundary_s8_vs_s8_1(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            pdir = ws / "projects" / "sample_onboarding"
            (pdir / "sample_onboarding_log.md").write_text("# Log\n\n## 202611271544 · S8.1 Substep ✅\n- Done.\n", encoding="utf-8")
            (pdir / "sample_onboarding_plan.md").write_text("# Plan\n\n- S8.1: ✅ Done\n- S8: [ ] Next\n", encoding="utf-8")
            (pdir / "sample_onboarding_sbs.md").write_text("# SBS\n\n## S8 — Main step\n", encoding="utf-8")

            proc = subprocess.run(
                [sys.executable, str(ws / "scripts" / "close-project.py"), "sample_onboarding", "--step", "S8"],
                cwd=str(ws),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 1)
            self.assertIn("LOG_MISSING_STEP", proc.stderr)
            self.assertIn("PLAN_NOT_MARKED_DONE", proc.stderr)
            self.assertIn("SBS_STILL_CONTAINS_STEP", proc.stderr)

    def test_peer_review_rejects_duplicate_sections(self) -> None:
        dup_body = (
            "## VERDICT\nACCEPTED\n"
            "## VERIFIED\n- First pass.\n"
            "## VERIFIED\n- Second pass.\n"
            "## NOT VERIFIED\n- None.\n"
            "## FINDINGS\nNone.\n"
            "## LAW COLLISIONS\nNone.\n"
        )
        ok, errs = PEER_REVIEW.validate_review_body(dup_body)
        self.assertFalse(ok)
        self.assertTrue(any("DUPLICATE_SECTION: ## VERIFIED" in e for e in errs), errs)

    def test_check_quota_record_prints_dtg(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            ws = Path(tmp) / "ws"
            shutil.copytree(REPO_ROOT, ws, ignore=shutil.ignore_patterns(".git", "overlay", ".2mod1", ".claude/skills", ".agents/skills"))
            proc = subprocess.run(
                [sys.executable, str(ws / "scripts" / "check-quota.py"), "--record", "--harness", "claude", "--five-hour", "85", "--weekly", "1.2", "--reset-minutes", "120"],
                cwd=str(ws),
                capture_output=True,
                text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            self.assertIn("QUOTA_OK:", proc.stdout)
            self.assertRegex(proc.stdout, r"dtg=\d{12}")


BT = "`"  # a literal backtick, kept out of the test source's own shell quoting


class TestBacktickShellGuard(unittest.TestCase):
    """A shell command that zsh would run backticked text from: an unquoted heredoc body, or a double-quoted
    python -c argument. Both are denied before the shell runs; quoted forms and arithmetic shifts pass."""

    DENY_HEREDOC = [
        f"python3 - <<EOF\nprint({BT}date{BT})\nEOF\n",
        f"cat <<-EOF\n\tvalue {BT}id{BT}\n\tEOF\n",
        f"cat <<EOF\necho {BT}whoami{BT}\nEOF",
    ]
    DENY_PYTHON_C = [
        f'python3 -c "print({BT}date{BT})"',
        f'python -c "import os; os.system({BT}true{BT})"',
        f'python3 -u -c "print({BT}date{BT})"',
        f'env FOO=1 python3 -c "x={BT}id{BT}"',
    ]
    ALLOW = [
        f"cat <<'EOF'\necho {BT}date{BT}\nEOF\n",        # quoted delimiter: body is literal
        f'cat <<"EOF"\necho {BT}date{BT}\nEOF\n',         # double-quoted delimiter: literal
        f"cat <<\\EOF\necho {BT}date{BT}\nEOF\n",         # backslash delimiter: literal
        f"python3 -c 'print({BT}date{BT})'",              # single-quoted python -c: literal
        f'python3 -c "print(\\{BT}date\\{BT})"',          # escaped backticks inside double quotes
        f"cat <<EOF\nuse \\{BT}date\\{BT}\nEOF\n",        # escaped backticks in an unquoted body
        "cat <<EOF\nplain text\nEOF\n",
        "x=$((1<<2))\necho " + BT + "date" + BT,         # $(( )) left shift is not a heredoc
        "(( 1 << 8 ))\necho " + BT + "date" + BT,         # (( )) left shift is not a heredoc
        "echo $(( a<<b ))\necho " + BT + "date" + BT,
        f'python3 script.py -c "{BT}date{BT}"',           # -c after the script name belongs to the script
        f'python3 script.py "{BT}date{BT}"',
    ]

    def test_heredoc_and_python_c_denied(self) -> None:
        for cmd in self.DENY_HEREDOC:
            with self.subTest(cmd=cmd[:40]):
                self.assertEqual(ZSH_TRAPS.backtick_trap(cmd), "heredoc")
        for cmd in self.DENY_PYTHON_C:
            with self.subTest(cmd=cmd[:40]):
                self.assertEqual(ZSH_TRAPS.backtick_trap(cmd), "python_c")

    def test_quoted_forms_and_arithmetic_pass(self) -> None:
        for cmd in self.ALLOW:
            with self.subTest(cmd=cmd[:40]):
                self.assertIsNone(ZSH_TRAPS.backtick_trap(cmd))

    def test_fails_open_on_internal_error(self) -> None:
        from unittest import mock
        with mock.patch.object(ZSH_TRAPS, "_scan_backticks", side_effect=RuntimeError("boom")):
            self.assertIsNone(ZSH_TRAPS.backtick_trap(self.DENY_PYTHON_C[0]))
        self.assertIsNone(ZSH_TRAPS.backtick_trap(None))
        self.assertIsNone(ZSH_TRAPS.backtick_trap(""))

    def test_malformed_quoting_never_raises(self) -> None:
        for cmd in ["cat <<", "python3 -c \"unterminated " + BT, "echo '", "$((", "x=$(( 1 <<", "<<'", "\\"]:
            with self.subTest(cmd=cmd):
                self.assertIn(ZSH_TRAPS.backtick_trap(cmd), (None, "heredoc", "python_c"))

    def test_here_string_is_consumed_whole(self) -> None:
        # `<<<` is a here-string: its target is a word, never a heredoc delimiter (no body follows it).
        self.assertIsNone(ZSH_TRAPS.backtick_trap("cat <<< foo\necho " + BT + "date" + BT))
        self.assertEqual(ZSH_TRAPS.backtick_trap('cat <<< "$val"\npython3 -c "print(' + BT + 'date' + BT + ')"'),
                         "python_c")

    def test_prefix_commands_with_options_and_bundled_c(self) -> None:
        deny = [
            f'env -i python3 -c "print({BT}date{BT})"',           # env option without a value
            f'env -u HOME python3 -c "print({BT}date{BT})"',      # env option with a value
            f'sudo -u nobody python3 -c "print({BT}date{BT})"',   # sudo option with a value
            f'nice -n 10 python3 -c "print({BT}date{BT})"',       # nice option with a value
            f'python3 -uc "print({BT}date{BT})"',                 # bundled -u then -c
            f'python3 -Bc "print({BT}date{BT})"',                 # bundled -B then -c
        ]
        for cmd in deny:
            with self.subTest(cmd=cmd[:40]):
                self.assertEqual(ZSH_TRAPS.backtick_trap(cmd), "python_c")

    def test_python_c_guard_mutant_killers(self) -> None:
        deny = [
            f'python3 -W ignore -c "print({BT}date{BT})"',        # -W takes a value before -c
            f'python3 -X dev -c "print({BT}date{BT})"',           # -X takes a value before -c
            f'python3 -c"print({BT}date{BT})"',                   # attached -c with the script
            f'/usr/bin/python3 -c "print({BT}date{BT})"',         # absolute interpreter path
            f'nohup python3 -c "print({BT}date{BT})"',            # non-env prefix word
            f'command python3 -c "print({BT}date{BT})"',          # non-env prefix word
            f'time python3 -c "print({BT}date{BT})"',             # non-env prefix word
            f'sudo python3 -c "print({BT}date{BT})"',            # non-env prefix word
            f'echo hi; python3 -c "print({BT}date{BT})"',        # after ;
            f'echo hi | python3 -c "print({BT}date{BT})"',       # after |
            f'(python3 -c "print({BT}date{BT})")',                # after (
        ]
        for cmd in deny:
            with self.subTest(cmd=cmd[:50]):
                self.assertEqual(ZSH_TRAPS.backtick_trap(cmd), "python_c")
        allow = [
            f'python3 - -c "print({BT}date{BT})"',               # `-` is stdin: -c belongs to the script
            f'env -i python3 -c \'print({BT}date{BT})\'',        # single-quoted -c argument is literal
            f'python3 -c "print(1)" {BT}date{BT}',               # backticked argument after a clean -c
        ]
        for cmd in allow:
            with self.subTest(cmd=cmd[:50]):
                self.assertIsNone(ZSH_TRAPS.backtick_trap(cmd))

    def test_hook_denies_for_claude_with_fix_named(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "check-hard-stops.py")],
            input=json.dumps({"tool_name": "Bash", "tool_input": {"command": self.DENY_HEREDOC[0]}}),
            cwd=str(REPO_ROOT), capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        out = json.loads(proc.stdout)
        self.assertEqual(out["decision"], "block")
        self.assertIn("<<'EOF'", out["reason"])
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "check-hard-stops.py")],
            input=json.dumps({"tool_name": "Bash", "tool_input": {"command": self.DENY_PYTHON_C[0]}}),
            cwd=str(REPO_ROOT), capture_output=True, text=True,
        )
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("single-quote", json.loads(proc.stdout)["reason"])

    def test_hook_denies_for_antigravity_and_allows_quoted(self) -> None:
        def agy(cmd: str) -> dict:
            proc = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "check-hard-stops.py")],
                input=json.dumps({"toolCall": {"name": "run_command", "args": {"command": cmd}}}),
                cwd=str(REPO_ROOT), capture_output=True, text=True,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            return json.loads(proc.stdout)

        self.assertEqual(agy(self.DENY_HEREDOC[0])["decision"], "deny")
        self.assertEqual(agy(self.DENY_PYTHON_C[1])["decision"], "deny")
        self.assertEqual(agy(self.ALLOW[0])["decision"], "ask")
        self.assertEqual(agy(self.ALLOW[7])["decision"], "ask")


if __name__ == "__main__":
    unittest.main()
