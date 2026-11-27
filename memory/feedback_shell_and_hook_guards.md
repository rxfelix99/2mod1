---
name: feedback_shell_and_hook_guards
description: "Keep PreToolUse matchers static, avoid zsh bare '=' traps and in-place edits of running shell scripts, open new ledgers with 'x', diff against staging base before swaps, test write paths live, and read checker output before mutating state."
---
<!-- DTG: 202611271544 -->
# Shell, Hook Matcher, and Safe-Swap Discipline

- **Static `PreToolUse` matcher:** The harness `matcher` in `.claude/settings.json` (`Bash|Edit|Write|Read|Grep|Glob`) decides which tool calls reach `scripts/check-hard-stops.py`. Keep the matcher static even when `[hard_stops].protected_read_paths` is empty, and verify any new tool guard with a live denied call. (`Bash` read detection is best-effort regex, not a sandbox boundary.)
- **`zsh` bare `=` and glob quoting:** `banned_bash_regex` blocks bare `=` words such as `[ "$a" = "$b" ]` and unquoted `--include=*.py`. Do string comparisons in a short `python3` heredoc and quote globs (`--include='*.py'`).
- **Never edit a running shell script in place:** `zsh`/`sh` read scripts incrementally by file offset; editing mid-run corrupts remaining commands. Check `ps` excluding `$$`/`$PPID` (never `pgrep -fl`, which matches itself) or swap via atomic `mv`.
- **Safe swaps, ledgers, and dry runs:** Open new seed or ledger files with exclusive mode `"x"` (refuse if present), diff live targets against the staging base before swapping, test write paths on a disposable target (`--dry-run` stops before write branches), and read checker output before running state-changing commands (`&&` gates only on exit code).
