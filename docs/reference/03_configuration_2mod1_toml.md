<!-- DTG: 202611180935 -->
# Section 3 — Configuration (`2mod1.toml` & `2mod1.overlay.toml`)

`scripts/lib/config.py` loads `2mod1.toml` and deep-merges `<overlay_root>/2mod1.overlay.toml` if present (`$TWOMOD1_OVERLAY` overrides `[workspace] overlay_root`).

| Section.Key | Type | Default | Consumer(s) |
|---|---|---|---|
| `workspace.mode` | string | `"1mod"` | `watch.py`, `check-quota.py`, `peer-review.py` |
| `workspace.default_harness` | string | `"claude"` | `watch.py`, `extract-personality.py` |
| `workspace.overlay_root` | string | `"overlay"` | `config.py`, `setup-2mod1.py`, `verify-install.py` |
| `agents.exec_a_name` / `exec_b_name` | string | `"Solon"` / `"Scipio"` | `watch.py`, `sync-skills.py` |
| `paths.memory_dir` | string | `"memory"` | `check-memory-banks.py`, `retrieve-prompt-memories.py` |
| `paths.personality_dir` | string | `"overlay/personality"` | `verify-install.py`, `extract-personality.py` |
| `paths.projects_dir` | string | `"projects"` | `open-project.py`, `close-project.py`, `audit-project.py` |
| `paths.reviews_dir` | string | `"overlay/reviews"` | `peer-review.py` |
| `paths.watch_marker_file` | string | `"overlay/WATCH.md"` | `watch.py`, `verify-install.py` |
| `paths.fts_db_path` | string | `".2mod1/index.sqlite3"` | `index-store.py` |
| `caps.*` | int | See Section 2.2 | `verify-install.py`, `check-memory-banks.py`, `extract-personality.py` |
| `personality.transcript_paths` | list[str] | `[]` | `extract-personality.py` (fail-closed `P1`) |
| `stores.project_store` | string | `"git"` | `open-project.py`, `close-project.py`, `audit-project.py` |
| `overlay.override_skills` | list[str] | `[]` | `sync-skills.py` |
| `hooks.<event>` | list[str] | `[]` | `run-hook.py` |
| `hard_stops.*` | list[str] | `[]` / regexes | `check-hard-stops.py` |
| `versions.*` | string | Pinned versions | `verify-install.py`, docs |
