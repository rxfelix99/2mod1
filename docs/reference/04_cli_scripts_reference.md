<!-- DTG: 202611180936 -->
# Section 4 — CLI Scripts Reference

All scripts in `scripts/` use Python 3.9+ stdlib only.

| Script | Synopsis | Exit Codes |
|---|---|---|
| `setup-2mod1.py` | `[--mode 1mod\|2mod] [--harness claude\|agy] [--with-example-overlay] [--check]` | `0` ok, `1` fail |
| `verify-install.py` | `[--json]` | `0` ok, `1` fail |
| `watch.py` | `[--status \| --set <exec_a\|exec_b\|none> \| --check-writer <agent>]` | `0` ok, `1` denied/err, `2` duplicate marker |
| `sync-skills.py` | `[--check]` | `0` ok, `1` mismatch, `2` collision |
| `open-project.py` | `<slug>` | `0` ready/findings, `1` needs repair |
| `close-project.py` | `<slug> --step <SN>` | `0` ok, `1` missing evidence/mark |
| `audit-project.py` | `[<slug> \| --all]` | `0` clean, `1` findings |
| `check-memory-banks.py` | `[--since YYYY-MM-DD]` | `0` ok, `1` cap/link/git fail |
| `extract-personality.py` | `--agent <exec_a\|exec_b> [--transcript <p>] [--confirm-workspace <w>] [--check-cap] [--verify-load-prompt]` | `0` ok, `1` cap fail, `2` fail-closed, `3` schema mismatch |
| `peer-review.py` | `<artifact> --topic <slug> [--direction auto\|a_to_b\|b_to_a] [--dry-run] [--parse-only <f>]` | `0` ok, `1` fail/anti-sycophancy, `2` requires 2mod |
| `check-quota.py` | `[--status \| --record --harness <claude\|agy> --five-hour <n> --weekly <f> --reset-minutes <n>]` | `0` ok |
| `index-store.py` | `[--rebuild \| --search "<q>" [--limit N] [--json]]` | `0` ok |
| `run-hook.py` | `<session_start\|user_prompt_submit\|pre_invocation\|pre_tool_use> --harness <claude\|agy>` | `0` pass, `2` blocked |
| `check-hard-stops.py` | `[--payload-json <json>]` | `0` pass, `2` blocked |
| `check-dtg-stamps.py` | `[--check <files...>]` | `0` ok, `1` invalid DTG |
| `retrieve-prompt-memories.py` | `[--prompt <text>] [--limit N]` | `0` ok |
| `check-leak-scrub.py` | `[--blocklist <file>] [--git-history] [--root <dir>]` | `0` clean, `1` hits, `2` bad blocklist |
