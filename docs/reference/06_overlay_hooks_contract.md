<!-- DTG: 202611180936 -->
# Section 6 — Overlay Hooks Contract

`2mod1` exposes five upgrade-safe seams under `overlay/` (or `$TWOMOD1_OVERLAY`):

1. **Manifest Hook (`overlay/2mod1.overlay.toml`):** Deep-merged over `2mod1.toml` by `scripts/lib/config.py`.
2. **Law, Watch & Personality Includes:** `CLAUDE.md` (`@path`) and `GEMINI.md` (`@[label](path)`) load `overlay/OVERLAY_LAW.md` (`≤ 18,000 B`), `overlay/WATCH.md` (`≤ 500 B`), and single-slot `overlay/personality/exec_{a,b}.md` (`≤ 8,000 B`). Absent targets are skipped silently; run `verify-install.py` to confirm presence.
3. **Store & Hook Dispatcher Indirection:** `[stores]` (`project_store = "custom"`) delegates `open-project.py`, `close-project.py`, and `audit-project.py`. `[hooks]` chains overlay scripts after core hooks in `scripts/run-hook.py`.
4. **Separated Instance Repositories:** `overlay/memory/` (own git repo), `overlay/personality/`, `overlay/projects/`, and `overlay/reviews/` remain untouched by upstream `git merge --ff-only`.
5. **Skill & Hard-Stop Namespaces:** `overlay/skills/<name>/SKILL.md` adds new skills; overriding a core skill requires listing its name in `[overlay] override_skills` (otherwise `sync-skills.py` exits `2`). `[hard_stops]` appends `protected_paths`, `banned_bash_regex`, and `banned_mcp_args`.
