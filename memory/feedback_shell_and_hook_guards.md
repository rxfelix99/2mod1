---
name: feedback_shell_and_hook_guards
description: "Keep PreToolUse matchers static, avoid zsh bare '=' traps and in-place edits of running shell scripts, open new ledgers with 'x', diff against staging base before swaps, test write paths live, read checker output before mutating state, copy header DTGs from a clock reading, date fixtures in the past, never send osascript over ssh, and never give a rollback its own command block."
---
<!-- DTG: 202612041359 -->
# Shell, Hook Matcher, and Safe-Swap Discipline

- **Static `PreToolUse` matcher:** The harness `matcher` in `.claude/settings.json` (`Bash|Edit|Write|Read|Grep|Glob`) decides which tool calls reach `scripts/check-hard-stops.py`. Keep the matcher static even when `[hard_stops].protected_read_paths` is empty, and verify any new tool guard with a live denied call. (`Bash` read detection is best-effort regex, not a sandbox boundary.)
- **`zsh` bare `=` and glob quoting:** `banned_bash_regex` blocks bare `=` words such as `[ "$a" = "$b" ]` and unquoted `--include=*.py`. Do string comparisons in a short `python3` heredoc and quote globs (`--include='*.py'`).
- **Never edit a running shell script in place:** `zsh`/`sh` read scripts incrementally by file offset; editing mid-run corrupts remaining commands. Check `ps` excluding `$$`/`$PPID` (never `pgrep -fl`, which matches itself) or swap via atomic `mv`.
- **Safe swaps, ledgers, and dry runs:** Open new seed or ledger files with exclusive mode `"x"` (refuse if present), diff live targets against the staging base before swapping, test write paths on a disposable target (`--dry-run` stops before write branches), and read checker output before running state-changing commands (`&&` gates only on exit code).
- **Header DTGs are copied, never typed:** `trace_header_dtg` denies a net-new header stamp that matches no `date +%Y%m%d%H%M` reading this session. Read the clock, copy the output, or compute the stamp in the same command. Never split or encode a stamp to get past a guard.
- **The future-stamp guard reads data too:** it cannot tell a header from a test fixture or an expected value. Date fixtures in the past and pin "now" with a flag (e.g. `--now`), so tests never depend on the clock.
- **No `osascript` over `ssh`:** the remote Mac's Automation consent prompt has nobody to answer it; the call hangs about 2 minutes and fails `-1712` (`block_ssh_osascript`). Read files, plists or `launchctl` output instead.
- **A rollback never gets its own command block:** a user running steps top to bottom runs every fenced block, so a standalone undo block gets run right after a passing apply. Name the undo inside the FAIL line, or have the script print it only on failure.
