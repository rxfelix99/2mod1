<!-- DTG: 202611221814 -->
# Section 4 — CLI Scripts Reference (17 Tools)

All scripts in `scripts/` use the Python 3.9+ standard library only (zero third-party dependencies).

| Script | Synopsis and Behavior | Exit Codes |
|---|---|---|
| `setup-2mod1.py` | `[--mode 1mod\|2mod] [--harness claude\|agy] [--with-example-overlay] [--check]` — Initializes `overlay/` (updating `mode`/`default_harness` on existing `2mod1.overlay.toml` if passed), seeds memory Git repo, compiles skills, builds SQLite Full-Text Search 5 (FTS5) DB, runs `verify-install.py`. | `0` ok, `1` fail |
| `verify-install.py` | `[--json]` — Checks all 8 sentinel tokens, per-file caps, `AGY_EXPANDED_CAP_EXCEEDED` (`≤ 24,000 B`), combined always-on sums (`≤ 55,000 B`), `sync-skills.py --check`, `watch.py --status`, and SQLite FTS5. | `0` ok, `1` fail |
| `watch.py` | `[--status \| --set <exec_a\|exec_b\|none> \| --check-writer <agent>]` — Manages `overlay/WATCH.md`, detects duplicate markers across `AGENTS.md` + `WATCH.md`, refuses `--check-writer` on uninitialized clone. | `0` ok, `1` denied/err, `2` duplicate marker |
| `sync-skills.py` | `[--check]` — Compiles `skills/` + `overlay/skills/` into `.claude/skills/` and `.agents/skills/`. Refuses unapproved core skill overrides. | `0` ok, `1` mismatch, `2` collision |
| `open-project.py` | `<slug>` — Runs `audit-project.py` (or `stores.open_project_cmd`), prints structured verdict (`OPEN — ready`, `OPEN — with findings`, `NEEDS REPAIR`) and next `SN` + `Run on:`. | `0` ready/findings, `1` needs repair |
| `close-project.py` | `<slug> --step <SN>` — Verifies `## ... SN` level-2 heading in `_log.md`, `- SN. ✅` (or `- SN: ✅`) in `_plan.md`, and removal of `## SN —` from `_sbs.md`. | `0` ok, `1` missing evidence/mark |
| `audit-project.py` | `[<slug> \| --all]` — Audits core docs, date-time groups (DTGs), `**Goal:**` line, `[[wikilinks]]`, unbolded `- SN.`/`- SN:` index lines, banned `"Step N"`, `**Run on:**`, `**Paste:**`/`**Record:**`/`**Observed:**` contracts. | `0` clean, `1` findings |
| `check-memory-banks.py` | `[--since YYYY-MM-DD]` — Validates `MEMORY.md` (`≤ 17,000 B`), `INDEX_*.md` (`≤ 24,000 B`), bullets (`≤ 400 B`), frontmatter, reachability, `[[wikilinks]]`, and clean Git working tree in `memory_dir`. | `0` ok, `1` cap/link/git fail |
| `extract-personality.py` | `--agent <exec_a\|exec_b> [--transcript <p>] [--confirm-workspace <w>] [--allow-any-cwd] [--check-cap] [--verify-load-prompt] [--json]` — Validates `8,000 B` cap + `✗ N× · ✓ M×` ledger syntax (`--check-cap`), emits sentinel probe (`--verify-load-prompt`), or runs fail-closed `P1` transcript extraction. | `0` ok, `1` cap fail, `2` fail-closed, `3` schema mismatch |
| `peer-review.py` | `<artifact> --topic <slug> [--direction auto\|a_to_b\|b_to_a] [--model <m>] [--dry-run] [--parse-only <f>]` — Invokes off-watch harness headlessly read-only (`claude --tools ""`, `agy --mode plan` defaulting to `gemini-4-hydrogen-high`), validates Anti-Sycophancy sections, writes review file. | `0` ok, `1` fail/anti-sycophancy, `2` requires `2mod` |
| `check-quota.py` | `[--status \| --record --harness <claude\|agy> --five-hour <n> --weekly <f> --reset-minutes <n> [--peer-five-hour <n>] [--peer-weekly <f>]]` — Evaluates `OK`, `WARN`, `PARK`, `RELIEVE NOW` into `.2mod1/quota_state.json`. | `0` ok |
| `index-store.py` | `[--rebuild \| --search "<q>" [--limit N] [--json]]` — Indexes Markdown under `docs/`, `memory_dir`, `projects_dir`, `overlay/` into SQLite FTS5 (`porter unicode61`). | `0` ok |
| `run-hook.py` | `<session_start\|user_prompt_submit\|pre_invocation\|pre_tool_use> --harness <claude\|agy>` — Executes core hooks then `[hooks.<event>]` overlay commands, piping stdin through. | `0` pass, `2` blocked |
| `check-hard-stops.py` | `[--payload-json <json>]` — Validates `Bash`/`run_command` against `banned_bash_regex`, `Edit`/`Write` against `protected_paths`, and Model Context Protocol (MCP) args against `banned_mcp_args`. | `0` pass, `2` blocked |
| `check-dtg-stamps.py` | `[--check <files...> \| --all]` — Prints `DTG=YYYYMMDDTTTT` or validates header DTG stamps across scripts and Markdown. | `0` ok, `1` invalid DTG |
| `retrieve-prompt-memories.py` | `[--prompt <text>] [--limit N]` — Accepts `--prompt` or raw/JSON stdin (`{"prompt": ...}`), matches `INDEX_*.md` (`!= INDEX_archive.md`) with `3×` identifier + `df≤2` rare-entity + `1×` keyword scoring, `≤ 2` per-index cap, and anti-anchoring header. | `0` ok |
| `check-leak-scrub.py` | `[--blocklist <file>] [--git-history] [--root <dir>]` — Scans workspace (and optionally full `git log -p`) against external blocklist regexes/literals. | `0` clean, `1` hits, `2` bad blocklist |
