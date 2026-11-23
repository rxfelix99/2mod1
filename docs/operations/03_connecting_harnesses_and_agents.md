<!-- DTG: 202611221742 -->
# Chapter 3 — Connecting Harnesses and Agents

## 3.1 Why Two Complementary Executives
Single-model workflows inherit one model family's blind spots and tend to rationalize their own assumptions when reviewing their own work. `2mod1` starts cleanly with one model (`1mod`) and lets you add a second vendor (`2mod`) as an adversarial counterweight:
- **`Solon` (`exec_a`, Google Antigravity / Gemini):** Tuned as the broad-spectrum strategic thinker—strong on architecture, multi-document synthesis, and memory stewardship.
- **`Scipio` (`exec_b`, Anthropic Claude Code / Claude):** Tuned as the tactical planner and empirical counterweight—direct, clinical on `[measured]` evidence, and sharp at code/script audits and edge cases.

Both are **Trusted Advisors** bound by `AGENTS.md` and `roleplay_law.md` §XIII: neither softens collision reports, obscures negative test results, or presents passive neutral menus when evidence supports a defended recommendation.

## 3.2 1-Model Mode (\$20/mo Baseline)
In `1mod` mode, one executive works as sole writer:
- **Claude Pro (`claude`):** `python3 scripts/setup-2mod1.py --mode 1mod --harness claude` (`Scipio` active).
- **Google AI Pro (`agy`):** `python3 scripts/setup-2mod1.py --mode 1mod --harness agy` (`Solon` active).

In `1mod` mode you get epistemic verification, fault ledgers (`✗ / ✓`), byte-capped memory, FTS5 search, project lifecycle management, and `overlay/` isolation.

## 3.3 Upgrading to 2-Model Dual-Exec Mode (\$40/mo)
When a second subscription is added, switch `mode = "2mod"` via:
```bash
python3 scripts/setup-2mod1.py --mode 2mod
python3 scripts/watch.py --status
```
This activates **Sequential Naval Watch** (`overlay/WATCH.md` holds the single `**On watch: <Agent>**` marker) and **Read-Only Cross-Vendor Peer Review** (`scripts/peer-review.py`). Only the on-watch executive writes to shared memory or projects; the off-watch executive stands down to recharge its 5-hour and weekly quota pools and reviews work headlessly in read-only mode.

## 3.4 Verifying Workspace-Only Loading
`2mod1` writes nothing to `~/.claude/` or `~/.gemini/`. Verify isolation in a fresh workspace session:
- **Claude Code:** Run `/context` inside `2mod1/` and confirm only workspace `CLAUDE.md`, `AGENTS.md`, `roleplay_law.md`, and `overlay/*` files appear.
- **Tool-Free Sentinel Probe:** Generate the exact read-only load probes for your configured mode:
  ```bash
  python3 scripts/extract-personality.py --agent exec_b --verify-load-prompt
  ```

## 3.5 Model and Effort Selection
Match reasoning cost to task risk (`_plan` and `_sbs` steps record `**Run on:** <model> · <effort>`):
- **Planning, Architecture & Reviews (`S0`–`S2`, `S4`, `open-project`, `peer-review`):** Higher reasoning tier (`Opus · Medium` for `Scipio`; `Argon · Medium` or `Hydrogen · High` fallback for `Solon`).
- **Execution, Scripts & Routine Hygiene (`S3`, `S5`):** Standard execution tier (`Sonnet · Medium/High` for `Scipio`; `Hydrogen · Medium` or `Flash · Medium/High` for `Solon`).
- **Switch Cost:** Switching models mid-session invalidates prompt caches on some harnesses; switch at step boundaries.

## 3.6 Measured Cross-Harness Traps
Operating across both CLIs uncovered three non-obvious vendor behaviors built directly into `2mod1`:
1. **Antigravity Inlines `@[...]` Includes Before Its `24,000 B` File Limit:** During a padded context test (`S3`), `agy 1.5.11` expanded `@[...]` includes inline into `GEMINI.md`. At `27,795 B` expanded, it silently dropped `overlay/OVERLAY_LAW.md` and the tail of `GEMINI.md`; at `21,996 B ≤ 24,000 B`, all `6/6` sentinels loaded. Tightening `overlay_law_max_bytes` to `10,500 B` and checking `AGY_EXPANDED_CAP_EXCEEDED` in `verify-install.py` eliminates that silent drop.
2. **Silent Skip on Missing `@` Includes:** Both `claude` (`@path`) and `agy` (`@[label](path)`) silently skip missing include targets without error. That enables zero-config optional overlays, and `verify-install.py` reports `overlay_presence` explicitly so a typo never goes unnoticed.
3. **Headless Isolation & Missing `workspace` in `agy` Logs:** `peer-review.py` invokes `claude -p --tools "" --permission-mode plan` and `agy --mode plan ... -p` (flags first, `-p` last) to avoid macOS TCC prompts and off-watch edits. Because Antigravity JSONL logs omit a workspace field, `extract-personality.py` fails closed (`rc=2`) unless the path is explicitly configured or confirmed via `--confirm-workspace`.
