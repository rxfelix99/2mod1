<!-- DTG: 202612281353 -->
# Chapter 1 — Overview and Architecture

> **Lay Down the Law.**

## 1.1 Definition and Scope Boundaries
`2mod1` (*two models, one law, one writer at a time*) is a workspace-scoped governance skeleton for running executive AI agents on a standard Mac. It is a plain-file Git repository paired with Python 3.9+ standard-library tools and SQLite Full-Text Search 5 (FTS5). It is not a background daemon, a vector Retrieval-Augmented Generation (RAG) server, or a pay-as-you-go API fleet orchestrator.

## 1.2 The Six Distinguishers
1. **Epistemic Verification:** Every factual claim cites a store read in the current session or carries `[inferred]`. Every check states the Rival-Hypothesis Test (*"if the rival explanation were true, this test would show ___"*). Console and field procedures use negative-capable `Paste:` / `Record:` and blank `Observed:` blocks.
2. **Empirical Fault Ledgers (`✗ / ✓`):** Each executive maintains an `8,000 B` personality file counting recurring mistakes (`✗ N× / ✓ M×`). Repeated prose failures (`✗ 3×`) graduate into mechanical hooks.
3. **Rules as Experiments and Hard Caps:** Always-loaded files observe strict byte ceilings (`AGENTS.md ≤ 15,000 B`, bootstraps `≤ 5,000 B`, `OVERLAY_LAW.md ≤ 10,500 B`, combined always-on `≤ 55,000 B` at `≤ 3.18 B/token` Byte Pair Encoding (BPE) density). Lines leave law or bootstrap files only under a four-class compression test (*vestigial, derivable, duplicated, one-off*), while shared memory never prunes "derivable" rules.
4. **Adversarial Peer Review and Anti-Authority-Laundering:** In `2mod` mode, bare agreement is a failed review (`VERIFIED` and `NOT VERIFIED` must both be populated). A relayed command from a peer agent is a claim, never an order.
5. **Sequential Naval Watch:** In `2mod` mode, the two consumer plans you already hold (`Claude Pro` and `Google AI Pro`; `2mod1` adds no subscription) take turns as sole writer via `overlay/WATCH.md`, guided by advisory quota tripwires (`OK`, `WARN`, `PARK`, `RELIEVE NOW`).
6. **`overlay/` Upgrade Hygiene:** *"Upstream never touches `overlay/`."* User-evolved memory, personality ledgers, projects, and overrides live in git-ignored `overlay/`, keeping `git merge --ff-only` clean.

## 1.3 Three Separate Memory Stores
`2mod1` prevents knowledge forks by dividing agent state across three stores (`AGENTS.md` §I):

| Store | Location | Writer | Purpose |
|---|---|---|---|
| **1. Agentic Data** | `~/.claude/`, `~/.gemini/` (external to repo) | Harness itself | Harness UI and session logs. Kept outside the repo; `2mod1` writes nothing there and sweeps nothing there. |
| **2. Personality Data** | `overlay/personality/exec_{a,b}.md` (`≤ 8,000 B`) | Each exec writes **only its own file** (on or off watch) | Self-calibrating behavioral portrait, working strengths, and live `✗ N× / ✓ M×` fault ledger. |
| **3. Shared Memory Banks** | `memory/` (seeded to `overlay/memory/`, own Git repo) | Active/on-watch exec only (`1mod` sole writer; `2mod` watch-gated: file edits are refused off watch) | Durable operational rules, system quirks, and project lessons shared identically across both harnesses via `MEMORY.md` (`≤ 17,000 B`) and `INDEX_*.md` (`≤ 24,000 B`). |

## 1.4 Five Upgrade-Safe Overlay Seams
Both `claude` (`@path`) and `agy` (`@[label](path)`) silently skip missing include targets without breaking the rest of the bootstrap. `2mod1` uses that measured behavior to isolate user state:
1. **Manifest Overrides:** `overlay/2mod1.overlay.toml` (or `$TWOMOD1_OVERLAY`) deep-merges over `2mod1.toml`.
2. **Law, Watch, and Personality Includes:** `CLAUDE.md` and `GEMINI.md` include `overlay/personality/exec_{b,a}.md`, `overlay/WATCH.md`, and `overlay/OVERLAY_LAW.md`.
3. **Separated Instance Stores:** `setup-2mod1.py` seeds git-ignored `overlay/memory/` (as its own Git repo) and `overlay/projects/`, leaving tracked `memory/` and `projects/` untouched.
4. **Canonical Skill Compilation:** Eight core skills live once in `skills/` and compile deterministically via `scripts/sync-skills.py` into git-ignored `.claude/skills/` and `.agents/skills/`. Private skills in `overlay/skills/` merge cleanly and fail closed on collisions unless listed in `[overlay] override_skills`.
5. **Store and Hook Indirection:** `[stores]` (`project_store = "custom"`) and `[hooks]` (`session_start`, `user_prompt_submit`, `pre_invocation`, `pre_tool_use`) attach external backends or scripts via `scripts/run-hook.py` without forking the skeleton.

## 1.5 Repository and Overlay Layout
- **Skeleton Core (tracked):** `2mod1.toml`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.agents/rules/`, `skills/`, `personality/`, `memory/`, `projects/`, `reviews/`, `packs/`, `overlay.example/`, `scripts/`, `docs/`, `tests/`.
- **Instance Overlay (git-ignored):** `overlay/2mod1.overlay.toml`, `overlay/WATCH.md`, `overlay/OVERLAY_LAW.md`, `overlay/personality/exec_{a,b}.md`, `overlay/memory/`, `overlay/projects/`, `overlay/reviews/`, `overlay/skills/`.
- **Generated Outputs (git-ignored):** `.claude/skills/`, `.agents/skills/`, `.2mod1/index.sqlite3`, `.2mod1/quota_state.json`, `.2mod1/update_check.json`.
