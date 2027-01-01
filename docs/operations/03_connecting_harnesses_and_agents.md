<!-- DTG: 202701010139 -->
# Chapter 3 — Connecting Harnesses and Agents

## 3.1 Division of Labor Between Two Executives
A single-model setup inherits one model family's blind spots and tends to justify its own assumptions when reviewing its own work. `2mod1` starts cleanly on one model (`1mod`) and lets you add a second vendor (`2mod`) as a counterweight:
- **`Solon` (`exec_a`, Google Antigravity / Gemini):** Broad-spectrum strategic thinker, suited to architecture, multi-document synthesis, and memory stewardship.
- **`Scipio` (`exec_b`, Anthropic Claude Code / Claude):** Tactical planner and empirical counterweight, direct on `[measured]` evidence and sharp at code audits and edge cases.

Both are **Trusted Advisors** bound by `AGENTS.md` and `roleplay_law.md` §XIII: neither softens collision reports, omits negative test results, or hides behind passive neutral menus when the evidence supports a clear recommendation.

## 3.2 One-Model Baseline (One Plan You Already Have)
In `1mod` mode, one executive works as sole writer:
- **Claude Pro (`claude`):** `python3 scripts/setup-2mod1.py --mode 1mod --harness claude` (`Scipio` active).
- **Google AI Pro (`agy`):** `python3 scripts/setup-2mod1.py --mode 1mod --harness agy` (`Solon` active).

Even in `1mod` mode, you get epistemic verification, fault ledgers (`✗ / ✓`), byte-capped memory, SQLite Full-Text Search 5 (FTS5), project lifecycle tracking, and `overlay/` isolation.

## 3.3 Two-Model Watch Upgrade (Both Plans You Already Have)
`2mod1` adds no subscription: if you already hold both Claude Pro and Google AI Pro, switch `mode = "2mod"`:
```bash
python3 scripts/setup-2mod1.py --mode 2mod
python3 scripts/watch.py --status
```
This enables **Sequential Naval Watch** (`overlay/WATCH.md` holds the single `**On watch: <Agent>**` marker) and **Read-Only Cross-Vendor Peer Review** (`scripts/peer-review.py`). One captain, two executive officers, and one watch at a time: only the on-watch executive writes to shared memory or projects while the off-watch executive recharges its 5-hour and weekly quota pools and serves as a read-only reviewer. A first `2mod` setup puts `Scipio` on watch; to start with `Solon`, run `python3 scripts/watch.py --set exec_a`.

The `PreToolUse` hook backs the rule for shared memory and law: a file edit there by an executive that is not on watch is refused (`OFF_WATCH_WRITE_DENIED`), and by both while the marker is `none`. It does not check projects or shell commands, so there the rule rests on the agents. It is on by default from `v0.12.0`, so an existing `2mod` workspace gets it with the upgrade. To turn it off, set `block_off_watch_writes = false` under `[hard_stops]` in `overlay/2mod1.overlay.toml`.

## 3.4 Verification of Workspace-Only Loading
`2mod1` writes nothing to `~/.claude/` or `~/.gemini/`, and turns off Claude Code's auto memory for the workspace. Each harness still loads your user layer (global instruction file, personal skills, account connectors, user-scope MCP servers; Chapter 0 §0.4). Verify the workspace files load:
- **Claude Code:** Run `/context` inside `2mod1/` and confirm the workspace `CLAUDE.md`, `AGENTS.md`, `roleplay_law.md` and `overlay/*` files appear; any other memory file listed (such as `~/.claude/CLAUDE.md`) comes from your user layer, not from 2mod1.
- **Tool-Free Sentinel Probe:** Generate the read-only load probes for your configured mode:
  ```bash
  python3 scripts/extract-personality.py --agent exec_b --verify-load-prompt
  ```

## 3.5 Model and Effort Tier Discipline
Match reasoning cost to task risk (`_plan` and `_sbs` steps record `**Run on:** <model> · <effort>`):
- **Planning, Architecture, and Reviews (`S0`–`S2`, `S4`, `open-project`, `peer-review`):** Higher reasoning tier (`Opus · Medium` for `Scipio`; `Helium · High` for `Solon`).
- **Execution, Scripts, and Routine Hygiene (`S3`, `S5`):** Standard execution tier (`Sonnet · Medium/High` for `Scipio`; `Helium · Medium` for `Solon`). `Helium` is included in every Antigravity plan; `Neon` and `Carbon` need a paid Google AI Pro plan (or an eligible device trial) or Ultra ([Antigravity models](https://antigravity.google/docs/models), read 2027-01-01). All Gemini models share one unified `Gemini Models` 5-hour and weekly pool.
- **Switch Cost:** Switching models mid-session invalidates prompt caches on some harnesses; change models at step boundaries.

## 3.6 Measured Cross-Harness Traps
Operating across both command-line interface (CLI) tools uncovered three vendor behaviors encoded directly into `2mod1`:
1. **Antigravity Inlines `@[...]` Includes Before Its `24,000 B` File Limit:** During a padded context test (`S3`), `agy 1.5.11` expanded `@[...]` includes inline into `GEMINI.md`. At `27,795 B` expanded, it silently dropped `overlay/OVERLAY_LAW.md` and the tail of `GEMINI.md`; at `21,996 B ≤ 24,000 B`, `6/6` sentinels loaded. Tightening `overlay_law_max_bytes` to `10,500 B` and checking `AGY_EXPANDED_CAP_EXCEEDED` in `verify-install.py` catches that silent drop.
2. **Silent Skip on Missing `@` Includes:** Both `claude` (`@path`) and `agy` (`@[label](path)`) silently skip absent include targets without error. That enables zero-config optional overlays, and `verify-install.py` prints `overlay_presence` explicitly so a mistyped path never goes unnoticed.
3. **Headless Isolation and Missing `workspace` in `agy` Logs:** `peer-review.py` runs `claude -p --tools "" --permission-mode plan` and `agy --mode plan --settings <deny list> ... -p` (flags first, `-p` last) to avoid macOS permission prompts and off-watch edits. Plan mode alone does not stop Antigravity's agent from calling MCP servers; the `--settings` deny rules (`command`, `read_file`, `write_file`, `read_url`, `execute_url`, `download_url`, `mcp`) do, for subagents too. Because Antigravity JSONL logs omit a workspace field, `extract-personality.py` fails closed (`rc=2`) unless the path is listed in `2mod1.overlay.toml` or confirmed via `--confirm-workspace`.

## 3.7 Running Concurrent Command-Line Sessions
You can run `claude` and `agy` from the command line exactly as you would in VS Code side panels, using only what ships with macOS. Use one **Terminal.app** window on the Mac that holds your `2mod1/` checkout, with **one tab per session**. You do not need a terminal multiplexer, and `2mod1` installs none.

**Open and label sessions:**
1. **Terminal → Shell → New Tab** (`⌘T`) for each concurrent session. In each tab, run `cd` into your `2mod1/` checkout, then start `claude` or `agy`. Each tab is its own shell and its own conversation.
2. **Shell → Edit Title** (`⇧⌘I`): name each tab after its role and step (for example `scipio-S3`, `solon-review`), the way VS Code labels its panels.
3. **Window → Save Windows as Group…** once, with your usual tabs open. Later, **Window → Open Window Group** restores the whole layout. To restore it at launch, go to **Terminal → Settings → General → On startup, open**.

🛑 **Before you split a pane:** in Terminal.app, **View → Split Pane** (`⌘D`) shows a second view of the **same** shell, not a new one. It cannot hold a second concurrent session. Use a tab.

**Resume a closed or interrupted session** (the conversation stays on the machine that ran it):

| Harness | Most recent conversation | A specific conversation |
|---|---|---|
| Claude Code | `claude -c` | `claude --resume` (opens a picker) |
| Antigravity | `agy -c` | `agy --resume <ID>` (alias `-r`) |

*`agy` flags measured from `agy --help`, version `1.5.29`.*

**Concurrency and the watch:** tabs do not change the writer rule. In `2mod` mode, only the on-watch executive writes to shared memory and projects. Run the off-watch executive's tabs for reading and review only; its file edits to shared memory and law are refused (3.3). Two writing tabs of the same executive can edit the same file, as they can in VS Code. Keep one writing session per project at a time.

**Working on a remote Mac or VM over SSH:** open one local Terminal tab per session, each running its own `ssh` login. If the link drops, the live turn is lost but the conversation is not: reconnect and resume with the commands above. macOS includes `screen` but not `tmux` (measured on macOS `27.2`). A multiplexer only helps with long unattended runs that must outlive the connection. That is an optional addition outside `2mod1`, not a requirement.
