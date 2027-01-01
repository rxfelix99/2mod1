#!/usr/bin/env python3
# DTG: 202701010156 | STATUS: CURRENT
"""A search answers from the files as they are now: an upgrade or an edit needs no manual --rebuild."""
from __future__ import annotations

import importlib.util
import io
import os
import sqlite3
import sys
import tempfile
import unittest
from contextlib import redirect_stderr
from pathlib import Path
from unittest import mock

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
SPEC = importlib.util.spec_from_file_location("index_store", REPO_ROOT / "scripts" / "index-store.py")
store = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(store)

CFG = {"workspace": {"overlay_root": "overlay"},
       "paths": {"memory_dir": "memory", "projects_dir": "projects", "fts_db_path": ".2mod1/index.sqlite3"}}


class TestSearchIsFresh(unittest.TestCase):
    def setUp(self) -> None:
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name).resolve()
        (self.root / "docs").mkdir()
        self.page = self.root / "docs" / "a.md"
        self.page.write_text("# A\n\nalpha\n", encoding="utf-8")
        env = mock.patch.dict(os.environ)
        env.start()
        self.addCleanup(env.stop)
        os.environ.pop("TWOMOD1_OVERLAY", None)
        self.db, _ = store.rebuild_index(self.root, CFG)

    def hits(self, word: str) -> list[str]:
        return [h["relpath"] for h in store.search_index(self.root, CFG, word)]

    def test_a_changed_page_is_found(self) -> None:
        self.page.write_text("# A\n\nalpha and bravo\n", encoding="utf-8")
        self.assertEqual(self.hits("bravo"), ["docs/a.md"])

    def test_an_older_mtime_still_counts_as_a_change(self) -> None:
        self.page.write_text("# A\n\ndelta\n", encoding="utf-8")
        os.utime(self.page, (1_000_000_000, 1_000_000_000))
        self.assertEqual(self.hits("delta"), ["docs/a.md"])

    def test_an_added_page_is_found_and_a_removed_one_is_not(self) -> None:
        (self.root / "docs" / "b.md").write_text("# B\n\ncharlie\n", encoding="utf-8")
        self.assertEqual(self.hits("charlie"), ["docs/b.md"])
        self.page.unlink()
        self.assertEqual(self.hits("alpha"), [])

    def test_an_unreadable_index_is_rebuilt(self) -> None:
        self.db.write_bytes(b"not a database")
        self.assertEqual(self.hits("alpha"), ["docs/a.md"])

    def test_a_fresh_index_is_not_rebuilt(self) -> None:
        with mock.patch.object(store, "rebuild_index", side_effect=AssertionError("rebuilt")):
            self.assertEqual(self.hits("alpha"), ["docs/a.md"])

    def test_a_failed_refresh_answers_from_the_old_index_and_says_so(self) -> None:
        self.page.write_text("# A\n\nbravo\n", encoding="utf-8")
        err = io.StringIO()
        with mock.patch.object(store, "rebuild_index", side_effect=PermissionError("read-only")), redirect_stderr(err):
            self.assertEqual(self.hits("alpha"), ["docs/a.md"])
        self.assertIn("INDEX_STALE", err.getvalue())

    def test_an_overlay_outside_the_workspace_is_indexed_and_refreshed(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            note = Path(tmp).resolve() / "note.md"
            note.write_text("# N\n\necho\n", encoding="utf-8")
            os.environ["TWOMOD1_OVERLAY"] = str(note.parent)
            err = io.StringIO()
            with redirect_stderr(err):
                self.assertEqual(self.hits("echo"), [str(note)])
                note.write_text("# N\n\nfoxtrot and more\n", encoding="utf-8")
                self.assertEqual(self.hits("foxtrot"), [str(note)])
            self.assertEqual(err.getvalue(), "")

    def test_a_dangling_link_does_not_stop_the_refresh(self) -> None:
        (self.root / "docs" / "gone.md").symlink_to(self.root / "nowhere.md")
        self.page.write_text("# A\n\ngolf and more\n", encoding="utf-8")
        err = io.StringIO()
        with redirect_stderr(err):
            self.assertEqual(self.hits("golf"), ["docs/a.md"])
        self.assertEqual(err.getvalue(), "")

    def test_an_open_reader_survives_the_swap(self) -> None:
        conn = sqlite3.connect(str(self.db))
        self.addCleanup(conn.close)
        conn.execute("SELECT count(*) FROM docs_meta").fetchone()
        (self.root / "docs" / "b.md").write_text("# B\n\nhotel\n", encoding="utf-8")
        store.rebuild_index(self.root, CFG)
        self.assertEqual(conn.execute("SELECT count(*) FROM docs_meta").fetchone()[0], 1)
        self.assertEqual(self.hits("hotel"), ["docs/b.md"])

    def test_a_failed_rebuild_leaves_the_old_index_in_place(self) -> None:
        with mock.patch.object(store, "extract_title", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                store.rebuild_index(self.root, CFG)
        conn = sqlite3.connect(str(self.db))
        self.addCleanup(conn.close)
        self.assertEqual(conn.execute("SELECT count(*) FROM docs_meta").fetchone()[0], 1)
        self.assertEqual([p.name for p in self.db.parent.iterdir()], [self.db.name])


if __name__ == "__main__":
    unittest.main()
