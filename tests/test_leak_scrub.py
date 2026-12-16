#!/usr/bin/env python3
# DTG: 202612160424 | STATUS: CURRENT
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]


class TestLeakScrub(unittest.TestCase):
    def test_builtin_and_blocklist_detection(self) -> None:
        blocklist = REPO_ROOT / "tests" / "fixtures" / "sample_blocklist.txt"
        with tempfile.TemporaryDirectory() as tmp:
            d = Path(tmp)
            (d / "clean.md").write_text("# Clean document\n", encoding="utf-8")
            ok = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "check-leak-scrub.py"), "--root", str(d), "--blocklist", str(blocklist)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(ok.returncode, 0, ok.stdout + ok.stderr)

            sample_ip = ".".join(["192", "168", "1", "10"])
            (d / "dirty.md").write_text(f"Host internal-host-42 uses secret_codename_alpha at {sample_ip}\n", encoding="utf-8")
            bad = subprocess.run(
                [sys.executable, str(REPO_ROOT / "scripts" / "check-leak-scrub.py"), "--root", str(d), "--blocklist", str(blocklist)],
                capture_output=True,
                text=True,
            )
            self.assertEqual(bad.returncode, 1)
            self.assertIn("LEAK_SCRUB_FAIL", bad.stdout)

    def test_missing_blocklist_fails_closed(self) -> None:
        proc = subprocess.run(
            [sys.executable, str(REPO_ROOT / "scripts" / "check-leak-scrub.py"), "--blocklist", "/nonexistent/blocklist.txt"],
            cwd=str(REPO_ROOT),
            capture_output=True,
            text=True,
        )
        self.assertEqual(proc.returncode, 2)


SCRIPT = REPO_ROOT / "scripts" / "check-leak-scrub.py"
# Invented words. The allowed folder's own name carries the blocked word, as a
# real platform pack's folder does, so diff headers naming it must be excused.
WORD = "quillmarrow"
ALLOWED = "packs/quillmarrow-pack/"
GIT_ENV = {
    **os.environ,
    "GIT_CONFIG_GLOBAL": os.devnull,
    "GIT_CONFIG_NOSYSTEM": "1",
    "GIT_AUTHOR_NAME": "Test Author",
    "GIT_AUTHOR_EMAIL": "author@example.invalid",
    "GIT_COMMITTER_NAME": "Test Author",
    "GIT_COMMITTER_EMAIL": "author@example.invalid",
}


class TestLeakScrubAllow(unittest.TestCase):
    """Path exemptions: a blocklist line ending in ` @allow <dir>/`."""

    def setUp(self) -> None:
        self._tmp = tempfile.TemporaryDirectory()
        self.base = Path(self._tmp.name)
        self.repo = self.base / "repo"
        self.repo.mkdir()
        self.blocklist = self.base / "blocklist.txt"
        self.blocklist.write_text(f"# test blocklist\n{WORD} @allow {ALLOWED}\n", encoding="utf-8")

    def tearDown(self) -> None:
        self._tmp.cleanup()

    # helpers
    def git(self, *args: str) -> str:
        proc = subprocess.run(["git", "-C", str(self.repo), *args], capture_output=True, text=True, env=GIT_ENV)
        self.assertEqual(proc.returncode, 0, f"git {args}: {proc.stderr}")
        return proc.stdout

    def init_repo(self) -> None:
        self.git("init", "-q", "-b", "main")
        self.write("README.md", "# fixture\n")
        self.commit("base")

    def write(self, rel: str, text: str) -> None:
        p = self.repo / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def commit(self, message: str) -> None:
        self.git("add", "-A")
        self.git("commit", "-q", "--allow-empty", "-m", message)

    def scan(self, history: bool = True, env: "dict[str, str] | None" = None) -> subprocess.CompletedProcess:
        cmd = [sys.executable, str(SCRIPT), "--root", str(self.repo), "--blocklist", str(self.blocklist)]
        if history:
            cmd.append("--git-history")
        return subprocess.run(cmd, capture_output=True, text=True, env=env or GIT_ENV)

    def assert_clean(self, proc: subprocess.CompletedProcess) -> None:
        self.assertEqual(proc.returncode, 0, proc.stdout + proc.stderr)
        self.assertIn("LEAK_SCRUB_OK", proc.stdout)

    def assert_caught(self, proc: subprocess.CompletedProcess, where: str) -> None:
        self.assertEqual(proc.returncode, 1, proc.stdout + proc.stderr)
        self.assertIn(where, proc.stdout)

    # working tree
    def test_allowed_inside_folder_working_tree(self) -> None:
        self.write(ALLOWED + "README.md", f"Needs {WORD} 4 Pro.\n")
        self.assert_clean(self.scan(history=False))

    def test_caught_outside_folder_working_tree(self) -> None:
        self.write(ALLOWED + "README.md", f"Needs {WORD}.\n")
        self.write("docs/guide.md", f"Mentions {WORD} here.\n")
        proc = self.scan(history=False)
        self.assert_caught(proc, "docs/guide.md:1")
        self.assertNotIn(ALLOWED, proc.stdout)

    def test_sibling_folder_sharing_the_prefix_is_not_excused(self) -> None:
        self.write("packs/quillmarrow-pack-extra/a.md", f"{WORD}\n")
        self.assert_caught(self.scan(history=False), "packs/quillmarrow-pack-extra/a.md:1")

    def test_builtin_pattern_still_caught_inside_folder(self) -> None:
        home = "/" + "Users" + "/someone/"
        self.write(ALLOWED + "a.md", f"{WORD} lives at {home}x\n")
        self.assert_caught(self.scan(history=False), "USER_HOME_PATH")

    # git history
    def test_allowed_inside_folder_history(self) -> None:
        self.init_repo()
        self.write(ALLOWED + "README.md", f"Needs {WORD}.\n")
        self.commit("add the pack")
        self.write(ALLOWED + "README.md", "Needs nothing.\n")
        self.commit("edit the pack")
        self.assert_clean(self.scan())

    def test_caught_in_commit_message(self) -> None:
        self.init_repo()
        self.write(ALLOWED + "README.md", "Pack.\n")
        self.commit(f"feat: add the {WORD} pack")
        # A newer commit inside the folder: in log order its diff precedes the
        # message above, which must not inherit that diff's path.
        self.write(ALLOWED + "README.md", f"Pack for {WORD}.\n")
        self.commit("docs: expand the pack readme")
        proc = self.scan()
        self.assert_caught(proc, "git-history")
        self.assertEqual(proc.stdout.count("[BLOCKLIST:"), 1, proc.stdout)

    def test_caught_in_history_under_another_path(self) -> None:
        self.init_repo()
        self.write("docs/guide.md", f"Mentions {WORD}.\n")
        self.commit("add guide")
        self.write("docs/guide.md", "Mentions nothing.\n")
        self.commit("scrub guide")
        proc = self.scan()
        self.assert_caught(proc, "git-history")
        self.assertIn("docs/guide.md", proc.stdout)

    def test_evil_merge_on_other_branch_caught(self) -> None:
        # The word enters only in a merge commit's own resolution, on a branch
        # that is not checked out: only a scan of merge diffs (-m) sees it.
        self.init_repo()
        self.git("checkout", "-q", "-b", "side")
        self.write("side.md", "side\n")
        self.commit("side work")
        self.git("checkout", "-q", "main")
        self.write("main.md", "main\n")
        self.commit("main work")
        self.git("checkout", "-q", "side")
        self.git("merge", "-q", "--no-ff", "--no-commit", "main")
        self.write("docs/merged.md", f"Resolution adds {WORD}.\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "merge main")
        self.git("checkout", "-q", "main")
        self.assertFalse((self.repo / "docs" / "merged.md").exists())
        proc = self.scan()
        self.assert_caught(proc, "git-history")
        self.assertIn("docs/merged.md", proc.stdout)

    def test_renamed_out_of_folder_and_back_caught(self) -> None:
        # Pure renames carry no content lines under rename detection, so the
        # word's stay outside the folder is visible only with --no-renames.
        self.init_repo()
        self.write(ALLOWED + "notes.md", f"{WORD} notes\n")
        self.commit("add notes")
        (self.repo / "docs").mkdir()
        self.git("mv", ALLOWED + "notes.md", "docs/notes.md")
        self.commit("move notes out")
        self.git("mv", "docs/notes.md", ALLOWED + "notes.md")
        self.commit("move notes back")
        proc = self.scan()
        self.assert_caught(proc, "git-history")
        self.assertIn("docs/notes.md", proc.stdout)

    def test_path_with_space_and_non_ascii(self) -> None:
        self.init_repo()
        self.write(ALLOWED + "my notes.md", f"{WORD}\n")
        self.write(ALLOWED + "café guide.md", f"{WORD}\n")
        self.commit("add spaced and accented files")
        self.assert_clean(self.scan())
        self.write("docs/my notes.md", f"{WORD}\n")
        self.commit("add spaced file outside")
        (self.repo / "docs" / "my notes.md").unlink()
        self.commit("remove it")
        proc = self.scan()
        self.assert_caught(proc, "git-history")
        self.assertIn("docs/my notes.md", proc.stdout)

    def test_committed_binary_file_caught(self) -> None:
        self.init_repo()
        (self.repo / "assets").mkdir()
        (self.repo / "assets" / "blob.bin").write_bytes(b"\x00\x01\x02 " + WORD.encode() + b" \x00\xff\n")
        self.commit("add binary")
        (self.repo / "assets" / "blob.bin").unlink()
        self.commit("remove binary")
        proc = self.scan()
        self.assert_caught(proc, "git-history")
        self.assertIn("assets/blob.bin", proc.stdout)

    def test_git_failure_fails_closed(self) -> None:
        self.write(".git", "gitdir: /nonexistent/broken\n")
        proc = self.scan()
        self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
        self.assertIn("FAIL_CLOSED", proc.stderr)

    # blocklist syntax
    def test_malformed_allow_fails_closed(self) -> None:
        self.write("a.md", "clean\n")
        bad_lines = [f"{WORD} {bad}" for bad in (
            "@allow", "@allow ", "@allow packs/x", "@allow /abs/", "@allow ../up/", "@allow packs/../x/",
            "@allow ./x/", "@allow packs//x/", "@allow packs/a/ packs/b/", "@allow packs/a/,packs/b/",
        )] + [
            f"@allow {ALLOWED}",            # no pattern
            f"{WORD}@allow {ALLOWED}",      # no space before the keyword: would block nothing
            f"{WORD} @allow{ALLOWED}",      # no space after it
            f"{WORD}@allow x @allow {ALLOWED}",  # a stray keyword inside the pattern
            "regex:quill(",                 # a regex that does not compile
        ]
        for bad in bad_lines:
            with self.subTest(bad=bad):
                self.blocklist.write_text(bad + "\n", encoding="utf-8")
                proc = self.scan(history=False)
                self.assertEqual(proc.returncode, 2, proc.stdout + proc.stderr)
                self.assertIn("FAIL_CLOSED", proc.stderr)

    def test_several_allowed_folders(self) -> None:
        self.blocklist.write_text(f"{WORD} @allow {ALLOWED} @allow docs/extra/\n", encoding="utf-8")
        self.write(ALLOWED + "a.md", f"{WORD}\n")
        self.write("docs/extra/b.md", f"{WORD}\n")
        self.assert_clean(self.scan(history=False))
        self.write("docs/c.md", f"{WORD}\n")
        self.assert_caught(self.scan(history=False), "docs/c.md:1")

    def test_regex_line_with_allow(self) -> None:
        self.blocklist.write_text(f"regex:quill\\w+ @allow {ALLOWED}\n", encoding="utf-8")
        self.write(ALLOWED + "a.md", "quillstone\n")
        self.assert_clean(self.scan(history=False))
        self.write("b.md", "quillstone\n")
        self.assert_caught(self.scan(history=False), "b.md:1")

    def test_line_without_allow_unchanged(self) -> None:
        self.blocklist.write_text(f"{WORD}\n", encoding="utf-8")
        self.write(ALLOWED + "a.md", f"{WORD}\n")
        self.assert_caught(self.scan(history=False), ALLOWED + "a.md:1")

    def test_tab_separated_allow_is_honoured(self) -> None:
        self.blocklist.write_text(f"{WORD}\t@allow\t{ALLOWED}\n", encoding="utf-8")
        self.write(ALLOWED + "a.md", f"{WORD}\n")
        self.assert_clean(self.scan(history=False))
        self.write("b.md", f"{WORD}\n")
        self.assert_caught(self.scan(history=False), "b.md:1")

    def test_carriage_return_cannot_spoof_a_diff_header(self) -> None:
        # A bare CR inside a committed line must not start a new line for the
        # parser: git splits on LF only, so a CR-hidden header is content.
        self.init_repo()
        (self.repo / "docs").mkdir()
        (self.repo / "docs" / "leak.txt").write_bytes(
            b"x\rdiff --git a/" + ALLOWED.encode() + b"x b/" + ALLOWED.encode() + b"x\n" + WORD.encode() + b"\n")
        self.commit("add")
        (self.repo / "docs" / "leak.txt").unlink()
        self.commit("remove")
        proc = self.scan()
        self.assert_caught(proc, "git-history")
        self.assertIn("docs/leak.txt", proc.stdout)

    def test_hostile_user_git_config(self) -> None:
        # User config that changes merge, prefix, colour, rename and submodule
        # output must not change what the gate parses.
        hostile = self.base / "hostile.gitconfig"
        hostile.write_text(
            "[log]\n\tdiffMerges = combined\n\tdecorate = full\n\tshowSignature = false\n"
            "[diff]\n\tnoprefix = true\n\tmnemonicPrefix = true\n\trenames = copies\n\tsubmodule = log\n"
            "[color]\n\tui = always\n[format]\n\tpretty = oneline\n", encoding="utf-8")
        self.init_repo()
        self.write(ALLOWED + "a.md", "a\n")
        self.commit("pack")
        self.git("checkout", "-q", "-b", "side")
        self.write("side.md", "side\n")
        self.commit("side work")
        self.git("checkout", "-q", "main")
        self.write("main.md", "main\n")
        self.commit("main work")
        self.git("checkout", "-q", "side")
        self.git("merge", "-q", "--no-ff", "--no-commit", "main")
        self.write("docs/merged.md", f"Resolution adds {WORD}.\n")
        self.write(ALLOWED + "a.md", f"a {WORD}\n")
        self.git("add", "-A")
        self.git("commit", "-q", "-m", "merge main")
        self.git("checkout", "-q", "main")
        proc = self.scan(env={**GIT_ENV, "GIT_CONFIG_GLOBAL": str(hostile)})
        self.assert_caught(proc, "docs/merged.md")
        self.assertNotIn(ALLOWED, proc.stdout)


class TestLeakScrubParsers(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        from importlib.util import module_from_spec, spec_from_file_location
        spec = spec_from_file_location("check_leak_scrub", SCRIPT)
        cls.mod = module_from_spec(spec)
        spec.loader.exec_module(cls.mod)  # type: ignore[union-attr]

    def test_unquote_rejects_bad_octal(self) -> None:
        self.assertIsNone(self.mod.unquote_c('"\\999"'))
        self.assertIsNone(self.mod.unquote_c('"\\12"'))
        self.assertEqual(self.mod.unquote_c('"a\\303\\251\\t\\"\\\\"'), 'aé\t"\\')

    def test_quoted_sides_must_match(self) -> None:
        self.assertIsNone(self.mod.path_from_diff_git('"a/docs/x.md" "b/packs/p/x.md"'))
        self.assertIsNone(self.mod.path_from_diff_git('"a/docs/x.md"x"b/docs/x.md"'))
        self.assertEqual(self.mod.path_from_diff_git('"a/d/caf\\303\\251.md" "b/d/caf\\303\\251.md"'), "d/café.md")

    def test_unknown_diff_header_resets_the_path(self) -> None:
        rules = [("BLOCKLIST:w", __import__("re").compile(r"\bw\b"), ("packs/p/",))]
        text = "commit 1\n\ndiff --git a/packs/p/a.md b/packs/p/a.md\n@@ -0,0 +1 @@\n+w\ndiff --cc docs/x.md\n@@@ -1,1 -1,1 +1,1 @@@\n++w\n"
        hits = self.mod.scan_git_history(text, rules)
        self.assertEqual(len(hits), 1, hits)
        self.assertIn(":8", hits[0])


if __name__ == "__main__":
    unittest.main()
