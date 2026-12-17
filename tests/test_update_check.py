#!/usr/bin/env python3
# DTG: 202612171526 | STATUS: CURRENT
"""check-update.py: a weekly, silent-on-failure, advisory look at the release tags of the remote you cloned from."""
from __future__ import annotations

import importlib.util
import json
import subprocess
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
spec = importlib.util.spec_from_file_location("check_update", REPO_ROOT / "scripts" / "check-update.py")
CU = importlib.util.module_from_spec(spec)
spec.loader.exec_module(CU)

DAY = 86400
GIT_ENV = {"GIT_AUTHOR_NAME": "t", "GIT_AUTHOR_EMAIL": "t@t", "GIT_COMMITTER_NAME": "t",
           "GIT_COMMITTER_EMAIL": "t@t", "PATH": "/usr/bin:/bin:/usr/local/bin:/opt/homebrew/bin"}


def git(*args: str, cwd: Path) -> None:
    subprocess.run(["git", *args], cwd=str(cwd), check=True, capture_output=True, env=GIT_ENV)


class Fixture:
    """A bare 'upstream' with tags, and a clone of it at v0.8.0."""

    def __init__(self, td: str, upstream_tags: list[str]) -> None:
        base = Path(td)
        self.base = base
        self.seed = base / "seed"
        self.up = base / "up.git"
        seed = base / "seed"
        seed.mkdir()
        git("init", "-q", "-b", "main", cwd=seed)
        (seed / "f").write_text("x")
        git("add", "f", cwd=seed)
        git("commit", "-q", "-m", "c", cwd=seed)
        git("tag", "-a", "v0.8.0", "-m", "r", cwd=seed)
        subprocess.run(["git", "clone", "-q", "--bare", str(seed), str(self.up)], check=True, capture_output=True)
        self.ws = base / "ws"
        subprocess.run(["git", "clone", "-q", "--branch", "v0.8.0", str(self.up), str(self.ws)], check=True,
                       capture_output=True)
        for t in upstream_tags:
            git("tag", "-a", t, "-m", "r", cwd=seed)
            git("push", "-q", str(self.up), t, cwd=seed)
        (self.ws / ".2mod1").mkdir()
        self.state = self.ws / ".2mod1" / "update_check.json"

    def publish(self, tag: str) -> None:
        git("tag", "-a", tag, "-m", "r", cwd=self.seed)
        git("push", "-q", str(self.up), tag, cwd=self.seed)

    def break_remote(self) -> None:
        subprocess.run(["git", "remote", "set-url", "origin", str(self.base / "gone.git")], cwd=str(self.ws), check=True)


CFG = {"updates": {"check": True, "interval_days": 7, "remote": "origin"}}


class TestUpdateCheck(unittest.TestCase):
    def test_newer_tag_is_announced_with_the_upgrade_command(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, ["v0.8.1", "v0.9.0", "v0.10.0"])
            msg = CU.check(f.ws, CFG, now=1000 * DAY)
            self.assertIsNotNone(msg)
            self.assertIn("v0.10.0", msg)  # numeric, not lexical, order
            self.assertIn("v0.8.0", msg)
            self.assertIn("git pull --ff-only origin main", msg)

    def test_up_to_date_is_silent(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, [])
            self.assertIsNone(CU.check(f.ws, CFG, now=1000 * DAY))

    def test_second_call_inside_the_interval_makes_no_network_call(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, ["v0.9.0"])
            CU.check(f.ws, CFG, now=1000 * DAY)
            f.publish("v1.0.0")
            msg = CU.check(f.ws, CFG, now=1003 * DAY)  # 3 days later: cache only, the new tag is not seen yet
            self.assertIn("v0.9.0", msg)
            self.assertNotIn("v1.0.0", msg)
            self.assertIn("v1.0.0", CU.check(f.ws, CFG, now=1008 * DAY))  # interval over: asks again

    def test_after_the_interval_it_asks_again_and_records_a_failed_attempt(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, ["v0.9.0"])
            CU.check(f.ws, CFG, now=1000 * DAY)
            f.break_remote()
            msg = CU.check(f.ws, CFG, now=1008 * DAY)
            self.assertIn("v0.9.0", msg)  # a failed ask keeps the last known answer
            self.assertEqual(json.loads(f.state.read_text())["checked"], 1008 * DAY)  # no retry storm

    def test_unreachable_remote_is_silent_and_never_raises(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, [])
            f.break_remote()
            self.assertIsNone(CU.check(f.ws, CFG, now=1000 * DAY))

    def test_disabled_makes_no_call_and_writes_no_state(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, ["v0.9.0"])
            self.assertIsNone(CU.check(f.ws, {"updates": {"check": False}}, now=1000 * DAY))
            self.assertFalse(f.state.exists())

    def test_no_release_tag_in_the_checkout_is_silent(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, ["v0.9.0"])
            git("checkout", "-q", "--orphan", "x", cwd=f.ws)
            git("tag", "-d", "v0.8.0", cwd=f.ws)
            (f.ws / "g").write_text("y")
            git("add", "g", cwd=f.ws)
            git("commit", "-q", "-m", "n", cwd=f.ws)
            self.assertIsNone(CU.check(f.ws, CFG, now=1000 * DAY))

    def test_pre_release_and_odd_tags_are_ignored(self) -> None:
        with tempfile.TemporaryDirectory() as td:
            f = Fixture(td, ["v0.9.0-rc1", "release-2", "v1"])
            self.assertIsNone(CU.check(f.ws, CFG, now=1000 * DAY))

    def test_session_start_dispatch_includes_it(self) -> None:
        self.assertIn("check-update.py", (REPO_ROOT / "scripts" / "run-hook.py").read_text())


if __name__ == "__main__":
    unittest.main()
