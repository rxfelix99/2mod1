<!-- DTG: 202611180934 -->
# Chapter 3 — Connecting Harnesses and Agents

## 3.1 1-Model Mode (\$20/mo Baseline)
In `1mod` mode, one executive works as sole writer:
- **Claude Pro (`claude`):** `python3 scripts/setup-2mod1.py --mode 1mod --harness claude` (`Scipio` active).
- **Google AI Pro (`agy`):** `python3 scripts/setup-2mod1.py --mode 1mod --harness agy` (`Solon` active).

## 3.2 Upgrading to 2-Model Dual-Exec Mode (\$40/mo)
When a second subscription is added, switch `mode = "2mod"` in `overlay/2mod1.overlay.toml` (or run `setup-2mod1.py --mode 2mod`). Check watch state at any time:

```bash
python3 scripts/watch.py --status
```

## 3.3 Verifying Workspace-Only Loading
`2mod1` writes nothing to `~/.claude/` or `~/.gemini/`. Verify in a fresh workspace session:
- **Claude Code:** Run `/context` inside `2mod1/` and confirm only workspace `CLAUDE.md`, `AGENTS.md`, `roleplay_law.md`, and `overlay/*` files appear.
- **Tool-free Sentinel Probe:** Emit the exact probe commands with:
  ```bash
  python3 scripts/extract-personality.py --agent exec_b --verify-load-prompt
  ```

## 3.4 Model and Effort Selection
- **Planning & Architecture (`S0`–`S2`, `S4`):** Use higher reasoning effort (`Opus · Medium` / `Argon · Medium` / `Hydrogen · High`).
- **Execution & Linting (`S3`, `S5`):** Use standard execution tier (`Sonnet · High` / `Hydrogen · Medium`).
- **Switch Cost:** Switching models mid-session invalidates prompt caches on some harnesses; switch at step boundaries.
