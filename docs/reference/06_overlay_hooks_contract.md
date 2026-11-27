<!-- DTG: 202611271544 -->
# Section 6 — Overlay Hooks and Custom Store Contract

`2mod1` exposes five upgrade-safe seams under `overlay/` (or `$TWOMOD1_OVERLAY`):

1. **Manifest Hook (`overlay/2mod1.overlay.toml`):** Deep-merged over `2mod1.toml` by `scripts/lib/config.py`.
2. **Law, Watch, and Personality Includes:** `CLAUDE.md` (`@path`) and `GEMINI.md` (`@[label](path)`) load `overlay/OVERLAY_LAW.md` (`≤ 10,500 B`), `overlay/WATCH.md` (`≤ 500 B`), and single-slot `overlay/personality/exec_{a,b}.md` (`≤ 8,000 B`). Absent targets are skipped silently by both harnesses; run `verify-install.py` to confirm presence and expanded `GEMINI.md` cap compliance (`≤ 24,000 B`).
3. **Store and Hook Dispatcher Indirection:**
   - Setting `stores.project_store = "custom"` delegates:
     - `open-project.py <slug>` → `<open_project_cmd> <slug>`
     - `close-project.py <slug> --step <SN>` → `<close_project_cmd> <slug> --step <SN>`
     - `audit-project.py [<slug> | --all]` → `<audit_project_cmd> [<slug> | --all]`
   - `scripts/run-hook.py <event> --harness <claude|agy>` runs core scripts first (`session_start`, `user_prompt_submit`, `pre_invocation`, `pre_tool_use`), then chains each script in `[hooks.<event>]` passing original stdin. Any non-zero exit stops the chain; `check-hard-stops.py` emits `{"decision": "block", "reason": "..."}` with exit code `2`.
4. **Separated Instance Repositories:** `overlay/memory/` (own Git repo), `overlay/personality/`, `overlay/projects/`, and `overlay/reviews/` remain untouched by upstream `git merge --ff-only`.
5. **Skill and Hard-Stop Namespaces:** `overlay/skills/<name>/SKILL.md` adds new skills; overriding a core skill requires listing its name in `[overlay] override_skills` (otherwise `sync-skills.py` exits `2`). `[hard_stops]` appends `protected_paths` (defaults to `["overlay/WATCH.md"]`), `protected_read_paths` (empty by default; `.claude/settings.json` ships static `PreToolUse` matcher `Bash|Edit|Write|Read|Grep|Glob`; `Bash` read matching is best-effort regex, not a sandbox boundary), `banned_bash_regex`, and `banned_mcp_args`.
