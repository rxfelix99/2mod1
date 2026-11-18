<!-- DTG: 202611180934 -->
# Chapter 1 — Overview and Architecture

## 1.1 What `2mod1` Is (and What It Is Not)
`2mod1` (*"Two models, one law, one writer at a time"*) is a workspace-scoped governance skeleton for running AI executive agents on a standard Mac. It is not a background daemon, a vector RAG database, or an API fleet orchestrator. It is a plain-file Git repository paired with Python 3.9+ standard-library tools and SQLite FTS5.

Software engineering agents rely on compilers and unit tests to catch errors. Non-code work—systems administration, architecture, research, and technical writing—has no compiler. `2mod1` supplies an epistemic verification contract for non-code work.

## 1.2 The Six Distinguishers
1. **Epistemic Verification:** Every factual claim cites a store read in-session or carries `[inferred]`. Every check answers the Rival-Hypothesis Test (*"if the rival explanation were true, this test would show ___"*). Console steps use Negative-Capable `Paste:` and blank `Observed:` blocks.
2. **Empirical Fault Ledgers (`✗ / ✓`):** Each executive maintains a capped (`8,000 B`) personality file counting recurring mistakes (`✗ N× / ✓ M×`). Repeated prose failures (`✗ 3×`) graduate into mechanical hooks.
3. **Rules as Experiments & Hard Caps:** Always-loaded files are bounded (`AGENTS.md` ≤ `15,000 B`, bootstraps ≤ `5,000 B`, `MEMORY.md` ≤ `17,000 B`, combined always-on ≤ `55,000 B`). Lines leave via a four-class compression test (*vestigial, derivable, duplicated, one-off*); if a removed rule's failure returns, the rule returns.
4. **Adversarial Peer Review & Anti-Authority-Laundering:** In `2mod` mode, bare agreement is a failed review (`VERIFIED` and `NOT VERIFIED` must both be populated). Relayed commands from a peer agent are claims, never orders.
5. **Sequential Naval Watch:** In `2mod` mode, two consumer \$20/month subscriptions (`Claude Pro` + `Google AI Pro`) take turns as sole writer via `overlay/WATCH.md`, guided by quota tripwires (`OK`, `WARN`, `PARK`, `RELIEVE NOW`).
6. **`overlay/` Upgrade Hygiene:** *"Upstream never touches `overlay/`."* User-evolved memory, personality, projects, and overrides live in git-ignored `overlay/`, keeping `git merge --ff-only` clean.

## 1.3 Architecture Layout
- **Skeleton Core (tracked):** `2mod1.toml`, `AGENTS.md`, `CLAUDE.md`, `GEMINI.md`, `.agents/rules/`, `skills/`, `scripts/`, `docs/`.
- **Instance Overlay (git-ignored):** `overlay/2mod1.overlay.toml`, `overlay/WATCH.md`, `overlay/OVERLAY_LAW.md`, `overlay/personality/exec_{a,b}.md`, `overlay/memory/`, `overlay/projects/`, `overlay/skills/`.
- **Generated Outputs (git-ignored):** `.claude/skills/`, `.agents/skills/`, `.2mod1/index.sqlite3`.
