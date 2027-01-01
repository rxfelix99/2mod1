<!-- DTG: 202701010145 -->
# Section 3 — Configuration (`2mod1.toml` and `2mod1.overlay.toml`)

`scripts/lib/config.py` loads `2mod1.toml` and deep-merges `<overlay_root>/2mod1.overlay.toml` if present (`$TWOMOD1_OVERLAY` overrides `[workspace] overlay_root`). Python `3.11+` uses standard-library `tomllib`; Python `3.9`–`3.10` uses the built-in `_fallback_toml_loads` parser verified for parity in `tests/test_config_and_watch.py`.

| Section.Key | Type | Default | Consumer(s) |
|---|---|---|---|
| `workspace.name` | string | `"2mod1"` | `config.py` |
| `workspace.mode` | string | `"1mod"` | `watch.py`, `check-hard-stops.py`, `check-quota.py`, `peer-review.py`, `extract-personality.py` |
| `workspace.default_harness` | string | `"claude"` | `watch.py`, `extract-personality.py` |
| `workspace.overlay_root` | string | `"overlay"` | `config.py`, `setup-2mod1.py`, `verify-install.py`, `index-store.py` |
| `agents.exec_a_name` / `exec_b_name` | string | `"Solon"` / `"Scipio"` | `watch.py`, `sync-skills.py`, `peer-review.py` |
| `agents.exec_a_harness` / `exec_b_harness` | string | `"agy"` / `"claude"` | `check-hard-stops.py` (tells which exec is writing; needs one `"agy"` and one `"claude"`) |
| `agents.exec_a_default_effort` / `exec_b_default_effort` | string | `"high"` / `"medium"` | Tier guidance (Chapter 3 §3.5); no script reads them |
| `agents.exec_a_tag` / `exec_b_tag` | string | `"::solon"` / `"::scipio"` | Conventions and digests |
| `agents.exec_a_prefix` / `exec_b_prefix` | string | `"solon: "` / `"scipio: "` | Memory commit discipline |
| `agents.exec_a_default_model` | string | `"gemini-helium"` | Planning and architecture |
| `agents.exec_a_peer_review_model` | string | `"gemini-helium-high"` | `peer-review.py` |
| `agents.exec_b_default_model` | string | `"opus"` | `peer-review.py` |
| `paths.memory_dir` | string | `"memory"` (`"overlay/memory"` post-setup) | `check-memory-banks.py`, `retrieve-prompt-memories.py`, `audit-project.py`, `check-hard-stops.py` |
| `paths.personality_dir` | string | `"overlay/personality"` | `verify-install.py`, `extract-personality.py` |
| `paths.projects_dir` | string | `"projects"` (`"overlay/projects"` post-setup) | `open-project.py`, `close-project.py`, `audit-project.py` |
| `paths.reviews_dir` | string | `"overlay/reviews"` | `peer-review.py` |
| `paths.watch_marker_file` | string | `"overlay/WATCH.md"` | `watch.py`, `verify-install.py`, `check-hard-stops.py` |
| `paths.fts_db_path` | string | `".2mod1/index.sqlite3"` | `index-store.py` |
| `caps.*` | int | See Section 2.2 | `verify-install.py`, `check-memory-banks.py`, `extract-personality.py` |
| `personality.transcript_paths` | list[str] | `[]` | `extract-personality.py` (fail-closed `P1`) |
| `stores.project_store` | string | `"git"` | `open-project.py`, `close-project.py`, `audit-project.py` |
| `stores.*_cmd` | string | `""` | Custom store command hooks (`open_project_cmd`, `close_project_cmd`, `audit_project_cmd`) |
| `overlay.override_skills` | list[str] | `[]` | `sync-skills.py` |
| `hooks.<event>` | list[str] | `[]` | `run-hook.py` (`session_start`, `user_prompt_submit`, `pre_invocation`, `pre_tool_use`, `hanging_items_cmd`, `turnover_status_cmd`) |
| `hard_stops.*` | list[str] | `["overlay/WATCH.md", "2mod1.toml", "overlay/2mod1.overlay.toml", ".2mod1/", "overlay/skills/", "overlay/scripts/", "overlay/guidance/", "2mod1_state_watch.json"]` / `[]` / regexes | `check-hard-stops.py` (`protected_paths`, `protected_read_paths`, `banned_bash_regex`, `banned_mcp_args`; `banned_bash_regex` skips heredoc bodies fed to a program other than a shell or `ssh`); an overlay list adds to the default, and `<list>_remove` drops a default entry |
| `hard_stops.block_ssh_osascript` / `trace_header_dtg` | bool | `true` / `true` | `check-hard-stops.py` (ssh `osascript` deny; untraced header-DTG deny) |
| `hard_stops.block_unbounded_search` / `unbounded_search_roots` | bool / list[str] | `true` / `[]` | `check-hard-stops.py` (denies `grep -r`, `rg`, `find` over `/`, `/Volumes`, `/Users`, `/home`, `~` or a listed root without a bound; an overlay list adds to the default) |
| `hard_stops.block_zsh_traps` | bool | `true` | `check-hard-stops.py` (denies a `PIPESTATUS` expansion, which zsh expands empty, a variable holding a quoted multi-word value run as a command word, which zsh does not split, and a backtick in an unquoted heredoc body or a double-quoted `python -c` argument, which zsh runs as a command; heredoc bodies fed to a program other than a shell or `ssh` are data) |
| `hard_stops.block_off_watch_writes` | bool | `true` | `check-hard-stops.py` (`2mod` only: denies a write by a file tool the hook sees (`Edit` and `Write` in Claude Code, every write tool in Antigravity) to `memory_dir`, `AGENTS.md`, any `.md` file under `.agents/rules/` or `<overlay_root>/OVERLAY_LAW.md` by an exec that is not on watch; with marker `none` nobody may write. If the marker is missing, repeated or unknown, the harness mapping is ambiguous, or the check fails, the call passes and the model is told `OFF_WATCH_NOT_CHECKED`. Shell commands are not covered) |
| `hard_stops.index_method_read_gate` | bool | `true` | `check-hard-stops.py` (refuses the session's first changing call until `memory_dir/INDEX_method.md` is read in full; `date`, `git status` and the read-only `guide-user.py` commands pass) |
| `caps.record_shape_big_bytes` / `record_current_max_bytes` | int | `20000` / `3000` | `check-memory-banks.py` (record-shape warning) |
| `updates.check` / `interval_days` / `remote` | bool / int / string | `true` / `7` / `"origin"` | `check-update.py` (session-start release-tag check; `check = false` makes no network call) |
| `guidance.level` | string | `"standard"` (setup writes `"guided"` into a new overlay) | `emit-guidance.py`, `run-hook.py`, `verify-install.py`; `guided` or `standard`, any other value acts as `standard` |
| `guidance.help` | string | `"auto"` | `guide-user.py`; `auto`, `more`, `some` or `less` |
| `guidance.max_hints_per_turn` / `guidance.max_hints_per_session` | int | `2` / `12` | `emit-guidance.py` (a refusal kind is always explained the first time) |
| `versions.claude_code` | string | `"2.1.352"` | Docs and schema pins |
| `versions.antigravity_cli` | string | `"1.6.7"` | Docs and schema pins |
| `versions.python_min` / `sqlite_min` | string | `"3.9"` / `"3.35"` | Prerequisites |

## Guided mode
Change the level and help with the switch, which edits only the `[guidance]` table of your overlay file (or edit that file by hand):

```bash
python3 scripts/guide-user.py level off      # or: level on
python3 scripts/guide-user.py help more      # also: some, less, auto
```

Setup prints the line that opens the first lesson (`claude "/guidance start"` or `agy -i "/guidance start"`); `verify-install.py` prints the live level at both levels.

**What protects your settings.** The config files, `.2mod1/` and the overlay's `skills/`, `scripts/` and `guidance/` folders are protected paths: an agent cannot edit them directly. A command naming `guide-user.py` or `setup-2mod1.py` asks you first (read-only forms pass, alone or chained with `;`, `&&` or `||`), and is refused in a headless run. A shell write to a protected path is caught best effort only. A state watch reports, at the next session start, any change no 2mod1 command made. Its baseline, `.2mod1/state_watch.json`, has a copy in the clone's git folder (`.git/2mod1_state_watch.json`, also protected): if the baseline is later deleted or damaged, the watch says so and lists the changes against the copy, at every session start until you run `python3 scripts/guide-user.py watch accept`. These controls protect you from a cooperative agent that makes mistakes, not from an adversary.
