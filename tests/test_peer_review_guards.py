#!/usr/bin/env python3
# DTG: 202612141428 | STATUS: CURRENT
"""peer-review.py guards: an empty or near-empty artifact is refused before any model call, and the
Antigravity reviewer runs under a --settings deny list covering every tool namespace (MCP included)."""
from __future__ import annotations

import json
import subprocess
import sys
import tempfile
import unittest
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


if __name__ == "__main__":
    unittest.main()
