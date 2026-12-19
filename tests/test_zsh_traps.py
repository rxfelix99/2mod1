#!/usr/bin/env python3
# DTG: 202612181653 | STATUS: CURRENT
"""zsh shell traps the PreToolUse hook denies: a PIPESTATUS expansion and a multi-word variable run as a command.

zsh is the login shell on macOS, for local commands and for commands sent over ssh to a Mac. Both traps fail
silently or confusingly there: `$PIPESTATUS` expands empty (a check built on it passes falsely), and an unquoted
`$G` holding "git -C dir" is not word-split, so zsh looks for a command literally named "git -C dir".
"""
from __future__ import annotations

import json
import subprocess
import sys
import unittest
from importlib.util import module_from_spec, spec_from_file_location
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))

from lib.zsh_traps import pipestatus_trap, varcmd_trap  # noqa: E402


def _load_script(name: str, mod_name: str):
    spec = spec_from_file_location(mod_name, REPO_ROOT / "scripts" / name)
    assert spec and spec.loader
    mod = module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


HARD_STOPS = _load_script("check-hard-stops.py", "check_hard_stops_zsh_traps")
CFG_ON = {"hard_stops": {"index_method_read_gate": False, "block_unbounded_search": False}}
CFG_OFF = {"hard_stops": {"index_method_read_gate": False, "block_unbounded_search": False, "block_zsh_traps": False}}

PIPE_DENY = [
    "make test | tee log; echo $PIPESTATUS",
    "false | true; echo ${PIPESTATUS[0]}",
    "ssh mac 'ls /x | wc -l; echo $PIPESTATUS'",
    'ssh mac "a | b; echo \\$PIPESTATUS"',
    "ssh mac zsh <<'EOF'\nfalse | true\necho $PIPESTATUS\nEOF",
]
PIPE_PASS = [
    "false | true; echo ${pipestatus[1]}",
    "grep -n PIPESTATUS notes.md",
    "echo $PIPESTATUSX",
    "python3 - <<'EOF'\nprint('$PIPESTATUS is bash-only')\nEOF",
    "cat > note.txt <<'EOF'\nuse ${pipestatus[1]}, not $PIPESTATUS\nEOF",
]

VAR_DENY = [
    ('G="git -C /tmp/repo"; $G status', "G"),
    ("G='git -C /tmp/repo'; $G status", "G"),
    ('G="git -C x" && ${G} log', "G"),
    ('G="git -C x"\necho start\n$G status', "G"),
    ('echo one\necho two\nG="git -C x"\n$G status', "G"),
    ('export RUN="python3 -m pytest"; $RUN -q', "RUN"),
    ('X=1 G="ls -la"; $G', "G"),
    ('G="git -C x"; if true; then $G status; fi', "G"),
    ('G="git -C x"; sudo $G status', "G"),
    ("cat > f <<'EOF'\nnotes\nEOF\nG=\"git -C x\"\n$G status", "G"),
    ("cat > f <<-EOF\n\tnotes\n\tEOF\nG=\"git -C x\"\n$G status", "G"),
]
VAR_PASS = [
    'G="git"; $G status',
    'G="git -C x"; ${=G} status',
    'G=(git -C x); $G[@] status',
    'G="git -C x"; echo $G',
    'G="a b"; cp "$G" /tmp/',
    "echo 'G=\"git -C x\"; $G status'",
    "cat > env.sh <<'EOF'\nG=\"git -C x\"\nEOF\n$G status",
    "cat > env.sh <<-EOF\n\tG=\"git -C x\"\n\tEOF\n$G status",
    'G="git -C x"; G=(git -C x); $G status',
    'typeset -a G; G="a b"; $G',
    '# G="git -C x"\n$G status',
    'X=1;echo $G',
    'X= "echo" $G',
    'D="/Volumes/My Drive"; ls "$D"',
]


class TestPipestatusTrap(unittest.TestCase):
    def test_deny(self):
        for cmd in PIPE_DENY:
            with self.subTest(cmd=cmd):
                self.assertTrue(pipestatus_trap(cmd))

    def test_pass(self):
        for cmd in PIPE_PASS:
            with self.subTest(cmd=cmd):
                self.assertFalse(pipestatus_trap(cmd))


class TestVarcmdTrap(unittest.TestCase):
    def test_deny(self):
        for cmd, name in VAR_DENY:
            with self.subTest(cmd=cmd):
                self.assertEqual(varcmd_trap(cmd), name)

    def test_pass(self):
        for cmd in VAR_PASS:
            with self.subTest(cmd=cmd):
                self.assertIsNone(varcmd_trap(cmd))

    def test_here_string_does_not_hide_a_later_command_word(self):
        # `<<<` is a here-string, not a heredoc: the command word on the next line must still be seen.
        self.assertEqual(varcmd_trap('G="git -C dir"\ncat <<< x\n$G status\n'), "G")

    def test_degenerate_inputs(self):
        for cmd in ["", "$", "=", '"', "'unterminated", 'G="a b', "<<", "\\", "$G", 'G="a b";']:
            with self.subTest(cmd=cmd):
                self.assertIsNone(varcmd_trap(cmd))
                pipestatus_trap(cmd)  # must not raise


class TestHookWiring(unittest.TestCase):
    """Both harnesses reach the guards: Claude Code `Bash` and Antigravity `run_command` (`CommandLine`)."""

    def _check(self, payload, cfg):
        return HARD_STOPS.check_payload(payload, cfg)

    def test_claude_bash_denied(self):
        ok, msg, _ = self._check({"tool_name": "Bash", "tool_input": {"command": PIPE_DENY[0]}}, CFG_ON)
        self.assertFalse(ok)
        self.assertIn("ZSH_PIPESTATUS", msg)
        ok, msg, _ = self._check({"tool_name": "Bash", "tool_input": {"command": VAR_DENY[0][0]}}, CFG_ON)
        self.assertFalse(ok)
        self.assertIn("ZSH_VARIABLE_COMMAND", msg)
        self.assertIn("${=G}", msg)

    def test_agy_run_command_denied(self):
        payload = {"toolCall": {"name": "run_command", "args": {"CommandLine": VAR_DENY[0][0]}}}
        ok, msg, _ = self._check(payload, CFG_ON)
        self.assertFalse(ok)
        self.assertIn("ZSH_VARIABLE_COMMAND", msg)

    def test_pass_and_switch_off(self):
        ok, _, _ = self._check({"tool_name": "Bash", "tool_input": {"command": PIPE_PASS[0]}}, CFG_ON)
        self.assertTrue(ok)
        ok, _, _ = self._check({"tool_name": "Bash", "tool_input": {"command": VAR_DENY[0][0]}}, CFG_OFF)
        self.assertTrue(ok)

    def test_cli_exit_codes(self):
        payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": PIPE_DENY[1]}})
        r = subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "check-hard-stops.py"), "--payload-json", payload],
                           capture_output=True, text=True, cwd=REPO_ROOT)
        self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
        self.assertIn("ZSH_PIPESTATUS", r.stdout)


class TestRealZshBehaviour(unittest.TestCase):
    """Calibrate the rule against zsh itself: what the guard denies must really fail there."""

    @unittest.skipUnless(Path("/bin/zsh").exists(), "zsh not installed")
    def test_zsh_does_not_split_a_command_variable(self):
        r = subprocess.run(["/bin/zsh", "-f", "-c", 'G="echo hi"; $G'], capture_output=True, text=True)
        self.assertNotEqual(r.returncode, 0)
        r = subprocess.run(["/bin/zsh", "-f", "-c", 'G="echo hi"; ${=G}'], capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "hi")

    @unittest.skipUnless(Path("/bin/zsh").exists(), "zsh not installed")
    def test_zsh_pipestatus_is_empty(self):
        r = subprocess.run(["/bin/zsh", "-f", "-c", "false | true; echo \"[$PIPESTATUS]\" ${pipestatus[1]}"],
                           capture_output=True, text=True)
        self.assertEqual(r.stdout.strip(), "[] 1")


if __name__ == "__main__":
    unittest.main()
