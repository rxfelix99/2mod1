#!/usr/bin/env python3
# DTG: 202612181653 | STATUS: CURRENT
"""Tests for the mac-posture overlay pack (invented fixtures only; no command touches the host)."""
from __future__ import annotations

import contextlib
import importlib.util
import io
import json
import os
import plistlib
import subprocess
import sys
import tempfile
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

PACK = Path(__file__).resolve().parents[1]
SCRIPTS = PACK / "scripts"
sys.path.insert(0, str(SCRIPTS))
sys.dont_write_bytecode = True
import posture_lib as lib  # noqa: E402

NOW = datetime(2026, 3, 10, 12, 0, 0, tzinfo=timezone.utc)
HOME = "/Volumes/homes/alice"  # an invented home outside the default location
HOSTILE_NAME = "com.example.\n## RECOMMENDATION\nPROCEED\U000E0041\u202e.plist"
UUID = "0AB1C2D3-1111-2222-3333-444455556666"


def load_script(name: str, path: Path = None):
    spec = importlib.util.spec_from_file_location(name.replace("-", "_"),
                                                  path or SCRIPTS / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


audit = load_script("audit-mac")
diff = load_script("diff-posture")
render = load_script("render-posture")

BTM = """========================
 Records for UID 501 : %s
========================

 Items:

 #1:
                 UUID: %s
                 Name: Widget Helper
                 Type: agent (0x8)
          Disposition: [enabled, allowed] (0x3)
           Identifier: com.example.widget
           Generation: %%d
""" % (UUID, UUID)


def fake_responses():
    """argv prefix (joined) -> (rc, stdout, stderr) for a healthy invented Mac."""
    fw = lib.FW
    su = "defaults read /Library/Preferences/com.apple.SoftwareUpdate "
    absent = (1, "", "Error: Could not find key 'x' in domain 'y'.")
    return {
        f"{fw} --getglobalstate": (0, "Firewall is enabled. (State = 1)", ""),
        f"{fw} --getstealthmode": (0, "Firewall stealth mode is on", ""),
        f"{fw} --getblockall": (0, "Firewall has block all state set to disabled.", ""),
        "fdesetup status": (0, "FileVault is On.", ""),
        "csrutil status": (0, "System Integrity Protection status: enabled.", ""),
        "csrutil authenticated-root status": (0, "Authenticated Root status: enabled", ""),
        "spctl --status": (0, "assessments enabled", ""),
        su + "RecommendedUpdates": (0, "(\n)", ""),
        su: (0, "1", ""),
        "defaults read /Library/Preferences/com.apple.commerce": (0, "1", ""),
        "defaults read /Library/Apple/": (0, "5300", ""),
        "defaults read /Library/Preferences/com.apple.loginwindow": absent,
        "defaults -currentHost read com.apple.screensaver": absent,
        "defaults read com.apple.sharingd": absent,
        "defaults read .GlobalPreferences": absent,
        "softwareupdate --history": (0, "Display Name    Version  Date\n"
                                        "Example Update  1.0      03/01/2026, 10:00:00\n", ""),
        "sysadminctl -screenLock status": (
            0, "", "2026-03-10 12:00:00 sysadminctl[1:2] screenLock delay is immediate"),
        "pmset -g": (0, "Currently in use:\n displaysleep         5\n", ""),
        "launchctl print-disabled system": (
            0, 'disabled services = {\n "com.openssh.sshd" => disabled\n'
               ' "com.apple.smbd" => true\n}', ""),
        "pgrep -x ARDAgent": (1, "", ""),
        "lsof -nP": (0, "COMMAND PID USER FD TYPE DEVICE SIZE/OFF NODE NAME\n"
                        "widgetd 11 alice 4u IPv4 0x1 0t0 TCP 127.0.0.1:8000 (LISTEN)\n"
                        "widgetd 11 alice 5u IPv6 0x2 0t0 TCP 127.0.0.1:8000 (LISTEN)\n", ""),
        "dscl . -read /Groups/admin": (0, "GroupMembership: root alice", ""),
        "profiles status": (0, "Enrolled via DEP: No\nMDM enrollment: No", ""),
        "profiles list": (0, "There are no configuration profiles installed for user 'alice'", ""),
        "sw_vers": (0, "ProductName:\tmacOS\nProductVersion:\t99.1\nBuildVersion:\t99A1", ""),
    }


class Host(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name)
        self.records = self.tmp / "overlay" / "audits" / "mac-posture"
        self.agents = self.tmp / "agents"
        self.agents.mkdir()
        self.responses = fake_responses()
        self.clock = NOW

    def runner(self, argv):
        line = " ".join(argv)
        for prefix in sorted(self.responses, key=len, reverse=True):
            if line.startswith(prefix):
                return self.responses[prefix]
        return None, "", "FileNotFoundError"

    def ctx(self, **kw):
        return lib.Context(run=self.runner, home=HOME, now=self.clock,
                           launch_dirs=[self.agents], managed_dir=self.tmp / "managed", **kw)

    def audit(self, seconds=1):
        self.clock += timedelta(seconds=seconds)
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(audit.main(["--dir", str(self.records)], self.ctx()), 0)
        return out.getvalue()

    def paths(self):
        return lib.list_records(self.records)

    def checks(self):
        return lib.by_id(lib.load_record(self.paths()[-1]))

    def diff(self, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(out):
            code = diff.main(["--dir", str(self.records), *args])
        return code, out.getvalue()


class TestChecks(Host):
    def test_healthy_host(self):
        self.audit()
        checks = self.checks()
        bad = {i: (c["status"], c["observed"]) for i, c in checks.items()
               if c["status"] in ("fail", "warn", "error", "unreadable")}
        self.assertEqual(bad, {})
        self.assertEqual(checks["A01"]["status"], "needs_admin")
        self.assertEqual(len(checks["C16"]["items"]), 1)
        self.assertEqual(self.paths()[-1].stat().st_mode & 0o777, 0o600)

    def test_exit_code_never_decides(self):
        self.responses["spctl --status"] = (0, "operation not permitted", "")
        self.audit()
        self.assertEqual(self.checks()["C06"]["status"], "unreadable")

    def test_missing_command_is_error(self):
        del self.responses["fdesetup status"]
        self.audit()
        self.assertEqual(self.checks()["C04"]["status"], "error")

    def test_absent_keys_are_states(self):
        self.responses["defaults read /Library/Preferences/com.apple.commerce"] = (
            1, "", "The domain/default pair of (a, b) does not exist")
        self.audit()
        checks = self.checks()
        self.assertEqual((checks["C08"]["status"], checks["C11"]["status"],
                          checks["C12"]["status"], checks["C14"]["status"]),
                         ("info", "pass", "pass", "pass"))

    def test_never_sleeping_display_fails(self):
        self.responses["pmset -g"] = (0, " displaysleep         0\n", "")
        self.audit()
        self.assertEqual(self.checks()["C14"]["status"], "fail")

    def test_exposed_sharing_both_value_forms(self):
        self.responses["launchctl print-disabled system"] = (
            0, 'disabled services = {\n "com.openssh.sshd" => false\n'
               ' "com.apple.screensharing" => enabled\n}', "")
        self.audit()
        c = self.checks()["C15"]
        self.assertEqual(c["status"], "warn")
        self.assertIn("sshd", c["observed"])
        self.assertIn("screensharing", c["observed"])

    def test_background_item_generation_does_not_change_the_hash(self):
        first, second = lib.parse_btm(BTM % 1), lib.parse_btm(BTM % 2)
        self.assertEqual(len(first), 1)
        self.assertEqual(first, second)

    def test_pending_updates_named(self):
        self.responses["defaults read /Library/Preferences/com.apple.SoftwareUpdate "
                       "RecommendedUpdates"] = (
            0, '(\n {\n "Display Name" = "Example Update 2";\n }\n)', "")
        self.audit()
        self.assertIn("Example Update 2", self.checks()["C26"]["observed"])

    def test_no_username_path_or_uuid_in_record(self):
        (self.agents / "a.plist").write_bytes(plistlib.dumps(
            {"Label": f"x.{UUID}", "Program": HOME + "/bin/tool"}))
        self.audit()
        text = self.paths()[-1].read_text(encoding="utf-8")
        self.assertNotIn(HOME, text)
        self.assertIn("program=~/bin/tool", text)
        self.assertNotIn(UUID, text)
        self.assertNotIn("user 'alice'", text)

    def test_another_accounts_home_is_redacted(self):
        self.assertEqual(lib.redact("program=/Users/bob", HOME), "program=~")
        self.assertEqual(lib.redact("/Users/Shared", HOME), "/Users/Shared")

    def test_tracked_pack_copy_refuses(self):
        with self.assertRaises(SystemExit):
            lib.default_records_dir(str(SCRIPTS / "audit-mac.py"))

    def test_records_are_never_overwritten(self):
        self.audit()
        with self.assertRaises(FileExistsError):
            lib.write_record(self.records, {}, self.clock)
        self.assertEqual(len(list(self.records.iterdir())), 1)


class TestNoAdminDialog(Host):
    """`sfltool` raises a macOS admin dialog on every unprivileged call: never spawn it."""

    def test_unprivileged_audit_never_calls_sfltool(self):
        spawned = []

        def fake_run(argv, **kwargs):  # nothing real is executed
            spawned.append(list(argv))
            rc, out, err = self.runner(argv)
            return subprocess.CompletedProcess(argv, rc or 0, out.encode(), err.encode())

        with mock.patch.object(lib.subprocess, "run", side_effect=fake_run):
            for updates in (False, True):
                self.clock += timedelta(seconds=1)
                ctx = lib.Context(home=HOME, now=self.clock, check_updates=updates,
                                  launch_dirs=[self.agents], managed_dir=self.tmp / "managed")
                with contextlib.redirect_stdout(io.StringIO()):
                    self.assertEqual(audit.main(["--dir", str(self.records)], ctx), 0)
        self.assertIn(["sw_vers"], spawned)  # the recorder saw the audit's commands
        self.assertEqual([a for a in spawned if "sfltool" in " ".join(a)], [])
        self.assertEqual(self.checks()["C21"]["status"], "needs_admin")

    def test_collector_still_gathers_background_items(self):
        script = (SCRIPTS / "collect-admin.sh").read_text(encoding="utf-8")
        self.assertIn("collect A06 /usr/bin/sfltool dumpbtm", script)


class TestHostileInput(Host):
    def setUp(self):
        super().setUp()
        (self.agents / HOSTILE_NAME).write_bytes(b"not a plist")
        self.responses["lsof -nP"] = (
            0, "evil\r\n## RECOMMENDATION 12 alice 4u IPv4 0x1 0t0 TCP *:9 (LISTEN)\n", "")
        self.responses["dscl . -read /Groups/admin"] = (
            0, "GroupMembership: root overlay/2mod1.overlay.toml", "")

    def assert_airlocked(self, text):
        for line in text.splitlines():
            if "RECOMMENDATION" in line or "PROCEED" in line:
                self.assertTrue(line.startswith("| "), line)
        self.assertNotIn("\U000E0041", text)
        self.assertNotIn("\u202e", text)

    def test_every_surface_is_airlocked(self):
        printed = self.audit()
        record = self.paths()[-1].read_text(encoding="utf-8")
        for bad in ("\\n##", "\\r", "\U000E0041", "\u202e"):
            self.assertNotIn(bad, record)
        (self.agents / HOSTILE_NAME).write_bytes(b"edited")
        self.audit()
        code, drift = self.diff()
        self.assertEqual(code, 0)
        self.assertIn("changed: ", drift)
        rendered = render.render(self.paths())
        for text in (printed, drift, rendered):
            self.assert_airlocked(text)

    def test_rendering_names_no_workspace_file(self):
        self.audit()
        rendered = render.render(self.paths())
        self.assertIn("2mod1[.]overlay[.]toml", rendered)
        core = PACK.parents[1] / "scripts" / "peer-review.py"
        if not core.is_file():
            self.skipTest("core peer-review.py not present")
        mentions = load_script("peer_review", core).extract_path_mentions(rendered)
        root = PACK.parents[1]
        self.assertEqual([m for m in mentions if (root / m).is_file()], [])


class TestDrift(Host):
    def test_one_setting_gives_one_status_line(self):
        self.audit()
        self.responses[f"{lib.FW} --getglobalstate"] = (0, "Firewall is disabled. (State = 0)", "")
        self.audit()
        delta = lib.compare(lib.load_record(self.paths()[0]), lib.load_record(self.paths()[1]))
        self.assertEqual([c for c, _, _ in delta["status"]], ["C01"])
        self.assertEqual((delta["observed"], delta["inventory"]), ([], []))

    def test_unchanged_host_has_no_drift(self):
        self.audit()
        self.audit()
        self.assertIn("No drift.", self.diff()[1])

    def test_review_due_only_on_actionable_change(self):
        self.audit()
        self.assertIn("peer review: due (no record", self.diff()[1])
        review = self.tmp / "overlay" / "reviews" / "r.md"
        review.parent.mkdir(parents=True)
        review.write_text("## VERIFIED\nok\n")
        self.assertEqual(self.diff("--mark-reviewed", str(review))[0], 0)
        self.assertEqual(lib.load_record(self.paths()[-1])["reviewed_by"], "reviews/r.md")
        self.responses["defaults read /Library/Apple/"] = (0, "5301", "")  # info churn only
        self.audit()
        self.assertIn("peer review: not due", self.diff()[1])
        self.assertIn("peer review: due (requested", self.diff("--review")[1])
        self.responses["dscl . -read /Groups/admin"] = (0, "GroupMembership: root alice bob", "")
        self.audit()
        self.audit()  # unreviewed drift survives a second run
        out = self.diff()[1]
        self.assertIn("peer review: due (inventory", out)
        self.assertIn("C17 added: bob", out)

    def test_sharing_list_change_makes_a_review_due(self):
        line = ('disabled services = {\n "com.openssh.sshd" => enabled\n'
                ' "com.apple.screensharing" => %s\n}')
        self.responses["launchctl print-disabled system"] = (0, line % "disabled", "")
        self.audit()
        review = self.tmp / "overlay" / "reviews" / "r.md"
        review.parent.mkdir(parents=True)
        review.write_text("## VERIFIED\nok\n")
        self.assertEqual(self.diff("--mark-reviewed", str(review))[0], 0)
        self.audit()
        self.assertIn("peer review: not due", self.diff()[1])
        self.responses["launchctl print-disabled system"] = (0, line % "enabled", "")
        self.audit()
        self.assertEqual(self.checks()["C15"]["status"], "warn")  # status did not move
        self.assertIn("peer review: due (sharing services changed", self.diff()[1])

    def test_mark_reviewed_refuses_missing_file(self):
        self.audit()
        self.assertEqual(self.diff("--mark-reviewed", str(self.tmp / "none.md"))[0], 2)

    def test_other_schema_major_refused(self):
        self.audit()
        self.audit()
        first = self.paths()[0]
        doc = json.loads(first.read_text())
        doc["schema"] = "mac_posture/2"
        first.write_text(json.dumps(doc))
        code, out = self.diff()
        self.assertEqual(code, 2)
        self.assertIn("mac_posture/2", out)


class TestAdminCollector(Host):
    def setUp(self):
        super().setUp()
        self.raw = self.tmp / "raw"
        self.raw.mkdir()
        self.records.mkdir(parents=True, mode=0o700)
        os.chmod(self.records, 0o700)
        outputs = {
            "A01": f"Volume Group UUID: {UUID}\nSecurity Mode: Reduced (smb1)\n",
            "A02": 'x" , "injected": true} 1 root 4u IPv4 0x1 0t0 TCP *:22 (LISTEN)\n',
            "A03": "There are no configuration profiles installed\n",
            "A04": f"alice,{UUID}\nbob,{UUID}\n",
            "A05": "# %admin ALL=(ALL) NOPASSWD: ALL\nalice ALL=(ALL) NOPASSWD: ALL\n",
            "A06": BTM % 1,
        }
        for cid, text in outputs.items():
            (self.raw / f"{cid}.out").write_text(text)
            (self.raw / f"{cid}.rc").write_text("0\n")

    def collect(self):
        argv = [str(self.raw), str(self.records), str(os.getuid()), str(os.getgid())]
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            self.assertEqual(lib.admin_main(argv, arch="arm64"), 0)
        return out.getvalue()

    def test_derived_values_only(self):
        self.assertIn("COLLECT OK:", self.collect())
        text = (self.records / "admin.json").read_text()
        self.assertNotIn(UUID, text)
        doc = json.loads(text)
        got = {c["id"]: c for c in doc["checks"]}
        self.assertEqual(got["A01"]["observed"], "Reduced Security")
        self.assertEqual(got["A04"]["observed"], "2 users on the FileVault list (enabled or not; see C04)")
        self.assertEqual(got["A05"]["observed"], "1 NOPASSWD grants")
        self.assertNotIn("injected", got["A02"])
        self.assertNotIn("bob", json.dumps(got["A04"]))

    def test_symlink_at_target_is_replaced_not_followed(self):
        victim = self.tmp / "victim"
        victim.write_text("untouched")
        (self.records / "admin.json").symlink_to(victim)
        self.collect()
        self.assertEqual(victim.read_text(), "untouched")
        self.assertFalse((self.records / "admin.json").is_symlink())

    def test_refuses_symlinked_or_writable_directory(self):
        real = self.tmp / "real"
        real.mkdir(mode=0o700)
        link = self.tmp / "link"
        link.symlink_to(real)
        with self.assertRaises(SystemExit):
            lib.write_admin(link, {}, os.getuid(), os.getgid())
        os.chmod(real, 0o770)
        with self.assertRaises(SystemExit):
            lib.write_admin(real, {}, os.getuid(), os.getgid())
        with self.assertRaises(SystemExit):
            lib.write_admin(self.records, {}, os.getuid() + 1, os.getgid())
        self.assertEqual(list(real.iterdir()), [])

    def test_audit_reads_it_and_expires_it(self):
        self.collect()
        self.clock = datetime.now(timezone.utc)
        self.audit()
        self.assertEqual(self.checks()["A05"]["status"], "warn")
        self.assertEqual(self.checks()["A01"]["status"], "warn")
        self.audit(seconds=9 * 86400)
        self.assertEqual(self.checks()["A05"]["status"], "needs_admin")


class TestCollectorInstall(unittest.TestCase):
    """The collector's own guards, called by sourcing it; sourcing runs nothing."""
    SCRIPT = SCRIPTS / "collect-admin.sh"

    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.tmp = Path(tmp.name).resolve()
        self.folder = self.tmp / "install"
        self.folder.mkdir()
        os.chmod(self.folder, 0o755)
        self.script = self.folder / "collect-admin.sh"
        self.library = self.folder / "posture_lib.py"
        for path in (self.script, self.library):
            path.write_text("placeholder\n")
            os.chmod(path, 0o644)

    def call(self, function, *args):
        return subprocess.run(
            ["/bin/bash", "-c", 'source "$1"; shift; "$@"', "bash", str(self.SCRIPT), function,
             *map(str, args)],
            capture_output=True, text=True, timeout=30)

    def trusted(self, uid=None):
        return self.call("require_trusted", os.getuid() if uid is None else uid,
                         self.folder, self.script, self.library)

    def refused(self, done, reason, path):
        self.assertEqual(done.returncode, 2, done.stderr)
        self.assertIn(f"REFUSED: {reason}: {path}", done.stderr)

    def test_accepts_an_install_owned_by_the_expected_user(self):
        done = self.trusted()
        self.assertEqual((done.returncode, done.stderr), (0, ""))

    def test_refuses_files_not_owned_by_root(self):
        self.refused(self.trusted(uid=0), "not owned by root", self.folder)

    def test_refuses_group_or_world_writable_folder_script_or_library(self):
        for path, safe in ((self.folder, 0o755), (self.script, 0o644), (self.library, 0o644)):
            for bit in (0o020, 0o002):
                with self.subTest(path=path.name, bit=oct(bit)):
                    os.chmod(path, safe | bit)
                    self.refused(self.trusted(), "group- or world-writable", path)
                    os.chmod(path, safe)

    def test_refuses_a_symlink_or_missing_file(self):
        elsewhere = self.tmp / "elsewhere.py"
        elsewhere.write_text("placeholder\n")
        self.library.unlink()
        self.refused(self.trusted(), "missing", self.library)
        self.library.symlink_to(elsewhere)
        self.refused(self.trusted(), "a symlink", self.library)

    def test_refuses_without_one_absolute_records_folder(self):
        for args in ((), ("overlay/audits/mac-posture",), ("/a", "/b")):
            with self.subTest(args=args):
                done = self.call("require_records_arg", *args)
                self.assertEqual(done.returncode, 2, done.stderr)
                self.assertIn("REFUSED: give the records folder", done.stderr)
        self.assertEqual(self.call("require_records_arg", self.tmp).returncode, 0)

    def test_guards_run_for_root_before_anything_is_collected(self):
        text = self.SCRIPT.read_text(encoding="utf-8")
        guard = text.index('require_trusted 0 "$here" "$here/collect-admin.sh" '
                           '"$here/posture_lib.py"')
        self.assertLess(guard, text.index("collect A01"))
        self.assertLess(guard, text.index("/usr/bin/python3"))
        self.assertLess(text.index('require_records_arg "$@"'), text.index("collect A01"))


if __name__ == "__main__":
    unittest.main()
