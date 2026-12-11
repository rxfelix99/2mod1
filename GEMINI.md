# GEMINI.md — Exec A (Antigravity) Bootstrap (202612111348)

Shared law (`AGENTS.md`) and `.agents/rules/` load per harness rules (`roleplay_law.md` always-on; `projects_law.md`, `workflow_law.md`, `output_versions_law.md`, and `delegation_law.md` on `model_decision`).

@[personality](overlay/personality/exec_a.md)
@[watch state](overlay/WATCH.md)
@[overlay law](overlay/OVERLAY_LAW.md)

## Harness Rules (Antigravity)
1. **Memory Entry Gate:** Before proposing a plan, research brief, architectural change, or verification check, read `MEMORY.md` and `INDEX_method.md` (plus `INDEX_tooling.md` when touching scripts, skills, or settings) from the active `memory_dir` configured in `2mod1.toml` / `overlay/2mod1.overlay.toml`. Cite governing records by filename. The `PreToolUse` hook enforces the `INDEX_method.md` read: the session's first changing call is refused until it has been read in full. (Ensure `python3 scripts/setup-2mod1.py` has been run before curating `memory_dir` or `projects_dir`.)
2. **Headless Subshells:** Non-interactive `agy` calls place flags first and `-p` last. For text-only critiques use `--mode plan` and prompt `'Use NO tools; reason from the text only'`. Non-interactive `claude -p` calls pass `--tools ""` unless an audited tool list is required.
3. **Native File Tools:** Use native file-reading tools (`read_file`, `grep_search`) rather than `python3 -c 'open(...)'` one-liners or unbounded recursive greps over `~/.claude` or `~/.gemini`.
4. **Post-Write Disk Verification:** After mutating a file, verify physical commit and non-zero size (`ls -l` or `wc -c`).
5. **Skills & Hooks:** Canonical skills compile into git-ignored `.agents/skills/` via `python3 scripts/sync-skills.py`. Hooks in `.agents/hooks.json` run from `.agents/` and dispatch through `python3 ../scripts/run-hook.py`.
6. **Scratch Files:** Write throwaway files only to `tmp/` (git-ignored), never to the repository root.
7. **Budget:** Keep this file ≤ 5,000 B (`wc -c`); Antigravity silently drops rule files over 24,000 B and excess files over the ~20k-token always-on budget.

Load sentinel (probe only; keep as the last line): SENTINEL-GEMINI-2mod1c03
