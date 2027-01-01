---
name: feedback_moving_a_folder
description: "Before and after moving a folder that other things point to: census symlink targets, sibling names, app databases and harness plugins as well as text; keep the migration tool out of its own target list; run every write twice."
---
<!-- DTG: 202701010143 -->
# Moving a Folder: What a Text Search Misses

1. **A link's target is not file content.** `grep` found no old path, yet scripts reached through symlinks outside the tree were dead. Census links before and after: `find <dir> -type l -lname '*<old path>*' -print`. Then use each outside consumer once.
2. **An exact-name search misses the siblings.** A `<name>_backups` folder beside the old location was left behind. List the parent (`find <parent> -maxdepth 1 -iname '*<name>*'`) and confirm each sibling with the user; a yes for the folder does not cover them.
3. **Some consumers live in an app's database.** On macOS, a Shortcuts "Run Shell Script" action kept the old path. Check Shortcuts, LaunchAgents, `~/Library/Services` and the crontab, and fix each in its own app, never by editing its database.
4. **A stored absolute path dies with the move.** Records that hold one (a run ledger, a cache) now point nowhere, and a backfill that reads through them can overwrite good records with poorer ones. Before any backfill, compare source and target in both directions.
5. **Claude Code keys a local-scope plugin by project path.** After a move the plugin did not load, while `claude plugin list` still called it enabled. Reinstall it from the new folder (`claude plugin install <plugin>@<marketplace> --scope local`) and call one of its tools in a fresh session.
6. **The migration tool is in its own target set.** A bulk rewriter holds the old path in its patterns and tests, so it lists itself for rewriting. Exclude it by name, test the exclusion, and run it from a copy outside the tree it changes.
7. **Run every write twice.** A step that leaves its output read-only fails on its own second run, which is the one a user needs after a fix. Write through a temporary file and `os.replace`, and have the test run the step twice.
8. **A UTF-16 file hides the old path from `grep`.** An AppleScript source file can be UTF-16, where a zero byte sits beside each ASCII character. Search each file's bytes for the path encoded as `utf-16-le` and `utf-16-be` too. Read a compiled `.scpt` with `osadecompile`.
9. **Exported files have a master.** A rewrite of the exported copy leaves the old path in the master document it came from. Compare each pair.
10. **A check loosened for the move needs a step that tightens it again.** One made to accept both paths kept accepting the old one, and hid what the move had missed. Plan its removal in the same plan.

Related: [[feedback_check_covers_what_it_reads]], [[feedback_shell_and_hook_guards]].
