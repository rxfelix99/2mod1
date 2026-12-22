#!/usr/bin/env python3
# DTG: 202612221412 | STATUS: CURRENT
"""verify-install.py text output names the skill-parity result and the budget headroom, so a reader of the
plain output can see parity was tested and how many bytes the always-on budget has left."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


def _load_verify(mod_name: str):
    spec = importlib.util.spec_from_file_location(mod_name, REPO_ROOT / "scripts" / "verify-install.py")
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _report(**over) -> dict:
    base = {
        "ok": True,
        "overlay_toml": None,
        "overlay_presence": {"WATCH.md": True},
        "always_on_claude_bytes": 13000,
        "always_on_agy_bytes": 14000,
        "always_on_max_bytes": 55000,
        "agy_expanded_bytes": 9000,
        "agy_expanded_max_bytes": 24000,
        "sentinels": {},
        "watch_status": "mode=1mod",
        "skill_parity_ok": True,
        "skill_parity": "SKILL_PARITY_OK: 3 rendered skill file(s) in sync",
        "fts5_ok": True,
        "errors": [],
        "warnings": [],
    }
    base.update(over)
    return base


def _text_output(report: dict) -> tuple[int, str, str]:
    verify = _load_verify("verify_install_output")
    verify.verify_workspace = lambda root=None: report
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        code = verify.main([])
    return code, out.getvalue(), err.getvalue()


class TestTextOutputShowsParityAndHeadroom(unittest.TestCase):
    def test_parity_ok_is_printed(self) -> None:
        code, out, _ = _text_output(_report())
        self.assertEqual(code, 0)
        self.assertIn("skill_parity: OK (SKILL_PARITY_OK: 3 rendered skill file(s) in sync)", out)

    def test_parity_failure_is_printed_on_stdout_too(self) -> None:
        code, out, err = _text_output(_report(ok=False, skill_parity_ok=False, skill_parity="",
                                              errors=["SKILL_PARITY: drift in foo"]))
        self.assertEqual(code, 1)
        self.assertIn("skill_parity: FAIL", out)
        self.assertIn("ERROR: SKILL_PARITY: drift in foo", err)

    def test_headroom_is_printed(self) -> None:
        _, out, _ = _text_output(_report())
        self.assertIn("headroom: claude=42000B agy=41000B of 55000B always-on; agy_expanded=15000B of 24000B", out)

    def test_negative_headroom_is_printed_signed(self) -> None:
        _, out, _ = _text_output(_report(ok=False, always_on_claude_bytes=56000, errors=["ALWAYS_ON_CAP_EXCEEDED"]))
        self.assertIn("claude=-1000B", out)

    def test_first_line_is_unchanged(self) -> None:
        _, out, _ = _text_output(_report())
        self.assertEqual(out.splitlines()[0],
                         "VERIFY_OK: claude_always_on=13000B agy_always_on=14000B (max 55000B) fts5=True")

    def test_live_report_carries_the_new_keys(self) -> None:
        verify = _load_verify("verify_install_output_live")
        report = verify.verify_workspace(REPO_ROOT)
        self.assertIsInstance(report["skill_parity_ok"], bool)
        self.assertIsInstance(report["agy_expanded_bytes"], int)
        self.assertIsInstance(report["agy_expanded_max_bytes"], int)


if __name__ == "__main__":
    unittest.main()
