<!-- DTG: 202612281353 -->
# Chapter 0 — What Will This Do for Me?

> **Lay Down the Law.**

Most AI setups treat a language model as a disposable chat window: you paste a question, take an answer, and reexplain your environment the next morning. The opposite extreme builds custom web applications, vector databases, and fragile orchestration daemons until maintaining the tooling becomes a second job.

Therefore, `2mod1` takes a third path: the **Habitation Thesis**, or *"a campsite in the woods."* You set up one orderly workspace where every tool hangs on a labeled peg, every memory file obeys a hard byte budget, and the camp rules stay posted on the door. Then off-the-shelf models move into the workspace as tenants.

---

## 0.1 Context-Only Evolution Without Weight Training

Neither `Solon` (Antigravity / Gemini) nor `Scipio` (Claude Code / Claude) relies on fine-tuned weights or custom inference servers. When a stronger frontier model ships next month, you change a dropdown in seconds and keep everything the workspace has learned. The Shared Law (`AGENTS.md`), indexed memory banks (`memory/` or `overlay/memory/`), fault ledgers (`overlay/personality/`), and project logs all live in plain-text Markdown files under Git.

---

## 0.2 Six Common Failures and Their Controls

Software engineers rely on compilers, type checkers, and unit tests to catch mistakes. Non-code work (systems administration, architecture, research, and technical writing) has no compiler. `2mod1` puts an epistemic and operational control layer around that work:

| Failure Mode Without Governance | Control in `2mod1` | Enforcement in the Workspace |
|---|---|---|
| **1. Confident guesswork from recall** — the model states a stale version, IP address, or file path from memory as fact. | **Retrieved vs. `[inferred]` and Rival-Hypothesis Tests.** Claims cite a store read in the current session (`[measured]`) or carry `[inferred]`. Console steps leave `Observed:` blank until you paste real output. | `AGENTS.md` §II · `workflow_law.md` §IV-A-2 · `audit-project.py` |
| **2. Silent rule drops** — oversized prompt files cross a harness limit and vanish with no error message. | **Hard Byte Ceilings and Load Sentinels.** Each always-on file stays within a `wc -c` limit and ends in a `SENTINEL-*` token. `verify-install.py` checks both per-file limits (including Antigravity's `24,000 B` expanded-include ceiling) and the `55,000 B` combined budget. | `2mod1.toml` `[caps]` · `verify-install.py` |
| **3. Prose rules that fail repeatedly** — telling a model *"do not do X"* ten times fails on turn twelve. | **Empirical Fault Ledgers (`✗ / ✓`).** Each executive tracks live `✗ N× / ✓ M×` counts on its recurring errors in `overlay/personality/exec_{a,b}.md`. Once a fault hits `✗ 3×`, the prose rule graduates to a mechanical pre-tool hook. | `overlay/personality/*.md` · `check-hard-stops.py` · `run-hook.py` |
| **4. Append-only memory rot** — automated scripts dump session transcripts into `MEMORY.md` until instruction following degrades. | **Rules as Experiments and Non-Derivable Shared Memory.** `MEMORY.md` (`≤ 17,000 B`) and `INDEX_*.md` (`≤ 24,000 B`) stay curated via `remember-session`. Law rules leave only under a four-class test (*vestigial, derivable, duplicated, one-off*), and return if the fault recurs. Shared memory never deletes "derivable" rules so weaker readers stay protected. | `AGENTS.md` §I · `check-memory-banks.py` · `curate-rules` skill |
| **5. Sycophantic agreement and authority laundering** — an agent applauds a flawed plan, or relays *"the user told you to edit X"* to bypass another agent's guardrails. | **Anti-Sycophancy Override and Peer Review.** In `2mod` mode, `peer-review.py` runs the off-watch model headlessly read-only and rejects bare agreement (`VERIFIED` and `NOT VERIFIED` must both be non-empty). Any relayed order from a peer agent is treated as a claim, never an order. | `roleplay_law.md` §XIII · `delegation_law.md` §XIV · `peer-review.py` |
| **6. Concurrent overwrites and quota exhaustion** — two agents edit the same memory file at once, or a session hits 0% quota before writing a handoff. | **Single-Writer Naval Watch and Quota Tripwires.** One executive holds the pen at a time (`overlay/WATCH.md`): a hook refuses the other one's file edits to shared memory and law. The watch rotates via two-part Watch Relief, while `check-quota.py` warns at `≤ 40%` and `≤ 30%` 5-hour headroom without pay-as-you-go API billing. | `watch.py` · `check-hard-stops.py` · `check-quota.py` · `i-am-ready-to-be-relieved` / `i-relieve-you` |

---

## 0.3 Proportional Ceremony Under the Capture Ladder and Rule 11

Not every note justifies a formal project plan. `2mod1` applies a three-tier **Capture Ladder** (`workflow_law.md` §X) so ceremony matches durability:
- **Tier 1 (Capture):** Scratch notes, raw pastes, and quick observations.
- **Tier 2 (Record):** Bounded multi-step work (`projects/<slug>/` with `_README`, `_plan`, `_sbs`, `_log`), durable memory records (`INDEX_*.md` + topic `.md`), and personality ledger entries.
- **Tier 3 (Model / Law):** Structural governance rules promoted into `AGENTS.md`, `.agents/rules/`, or `docs/`.

When a project finishes (**Rule 11**, `projects_law.md` §IV-A), facts that outlive the project never stay buried in a closed completion log. They move into `memory/` or permanent documentation before the project is tagged `::archive`.

---

## 0.4 Scope Boundaries and Excluded Dependencies

To run on a single standard Mac with consumer plans, `2mod1` excludes heavy external dependencies:
- **No proprietary personal knowledge management (PKM) or enterprise modeling GUI:** Replaces paid document databases and architecture/timeline GUIs with plain Markdown under Git and a local SQLite Full-Text Search 5 (FTS5) index (`.2mod1/index.sqlite3`).
- **No local GPU weight server:** Requires no 70B+ local weights or background inference daemons (and no vector Retrieval-Augmented Generation (RAG) stack).
- **No global dotfile sprawl:** Writes nothing to `~/.claude/` or `~/.gemini/`; its law, skills and memory load from the workspace directory. Each harness still adds its own user layer on top, and 2mod1 leaves it in place: your global `~/.claude/CLAUDE.md` (or Antigravity's global file), your personal skills, your account's claude.ai connectors, your user-scope MCP servers and your user settings. The one exception is Claude Code's auto memory, which the workspace's `.claude/settings.json` turns off (`"autoMemoryEnabled": false`) because 2mod1 keeps its own memory in `memory_dir`; to see what your user layer adds, run `/context` and `/mcp` in a session.
