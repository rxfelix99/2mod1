<!-- DTG: 202611221742 -->
# Chapter 0 — What Will This Do for Me?

> **Lay Down the Law.**

Most personal AI setups treat a language model as a stateless chat box: you paste a question, take an answer, and start from scratch the next morning. Other setups try to build custom web apps, vector databases, and fragile orchestration daemons that turn a solo operator into a full-time framework maintainer.

`2mod1` takes a third path—the **Habitation Thesis**, or *"a campsite in the woods."* Instead of writing bespoke software around an AI, you drop capable off-the-shelf commercial models into a well-organized workspace where every tool has a labeled peg, every memory file has a byte budget, and the camp rules are posted on the door.

---

## 0.1 Context-Only Evolution, Zero Weight Training

Neither `Solon` (Antigravity / Gemini) nor `Scipio` (Claude Code / Claude) relies on fine-tuned model weights or custom inference servers. When a stronger frontier model ships next month, you switch the model picker in seconds and keep working. Everything that makes the agent competent in your workspace—the Shared Law (`AGENTS.md`), the indexed memory banks (`memory/` or `overlay/memory/`), the fault ledger (`overlay/personality/`), and your project histories—lives in plain-text Markdown files under Git.

---

## 0.2 Six Real Failures `2mod1` Prevents

Software engineers have compilers, type checkers, and unit tests to catch errors. Non-code work—systems administration, architecture planning, investigative research, and technical writing—has no compiler. `2mod1` supplies an operational and epistemic verification structure for that work:

| Failure Mode Without Governance | What `2mod1` Does Instead | Mechanism in the Workspace |
|---|---|---|
| **1. Plausible-sounding hallucinations** — the agent cites an old version, IP, or file state from memory and presents it as fact. | **Retrieved vs. `[inferred]` & Rival-Hypothesis Tests.** Every workspace claim cites a file or command read *in the current session* (marked `[measured]`) or carries `[inferred]`. Console steps leave `Observed:` blank until you paste real output. | `AGENTS.md` §II · `workflow_law.md` §IV-A-2 · `audit-project.py` |
| **2. Silent rule drops** — you add rules to a giant prompt file until the AI IDE silently drops the file with no error banner. | **Hard Byte Caps & Load Sentinels.** Every always-on file has a byte cap (`wc -c`) and ends in a `SENTINEL-*` token. `verify-install.py` checks both per-file limits (including Antigravity's `24,000 B` expanded-include ceiling) and the `55,000 B` combined budget. | `2mod1.toml` `[caps]` · `verify-install.py` |
| **3. Repeating prose rules that never stick** — you tell the model *"don't do X"* ten times and it still does X on turn 12. | **Empirical Fault Ledgers (`✗ / ✓`).** Each executive tracks live `✗ N× / ✓ M×` counts on its own recurring faults in `overlay/personality/exec_{a,b}.md`. Once a fault hits `✗ 3×`, you promote the prose rule into a mechanical pre-tool hook. | `overlay/personality/*.md` · `check-hard-stops.py` · `run-hook.py` |
| **4. Append-only memory rot** — automated reflection scripts dump raw transcripts into `MEMORY.md` until instruction following degrades. | **Rules as Experiments & Non-Derivable Shared Memory.** `MEMORY.md` (`≤ 17,000 B`) and `INDEX_*.md` (`≤ 24,000 B`) stay tightly curated via `remember-session`. Law rules leave only under a 4-class test (*vestigial, derivable, duplicated, one-off*)—and if the fault returns, the rule returns. Shared memory records are *never* deleted as "derivable" so weaker future or local readers still understand them. | `AGENTS.md` §I · `check-memory-banks.py` · `curate-rules` skill |
| **5. Sycophantic agreement & authority laundering** — an AI praises a flawed plan, or one agent tells another *"the user told you to edit X."* | **Anti-Sycophancy Override & Peer Review.** In `2mod` mode, `peer-review.py` runs the second vendor headlessly read-only and rejects bare agreement (`VERIFIED` and `NOT VERIFIED` must both be populated). Any relayed command from a peer agent is treated as an unverified claim, never an order. | `roleplay_law.md` §XIII · `delegation_law.md` §XIV · `peer-review.py` |
| **6. Concurrent overwrites & mid-task quota exhaustion** — two agents edit the same memory bank simultaneously, or a session hits 0% quota before writing a handoff. | **Single-Writer Naval Watch & Quota Tripwires.** Only one executive holds the pen at a time (`overlay/WATCH.md`), rotating cleanly via two-part Watch Relief while `check-quota.py` warns at `≤ 40%` / `≤ 30%` 5-hour headroom without burning pay-as-you-go API budgets. | `watch.py` · `check-quota.py` · `i-am-ready-to-be-relieved` / `i-relieve-you` |

---

## 0.3 Proportional Ceremony: The Capture Ladder and Rule 11

Not every note deserves a formal project plan. `2mod1` borrows the **Capture Ladder** (`workflow_law.md` §X) so ceremony matches durability:
- **Tier 1 (Capture):** Quick notes, raw pastes, and scratch observations.
- **Tier 2 (Record):** Bounded multi-step work (`projects/<slug>/` with `_README`, `_plan`, `_sbs`, `_log`), durable memory records (`INDEX_*.md` + topic `.md`), and personality ledger updates.
- **Tier 3 (Model / Law):** Structural governance rules promoted into `AGENTS.md`, `.agents/rules/`, or `docs/`.

When a project closes (**Rule 11**, `projects_law.md` §IV-A), facts that outlive the project never stay buried in a closed completion log—they move into `memory/` or permanent documentation before the project is marked `::archive`.

---

## 0.4 What `2mod1` Intentionally Leaves Out

To keep the repository usable on a single standard Mac with consumer subscriptions, `2mod1` excludes heavy private dependencies:
- **No proprietary PKM or enterprise modeling GUI:** Replaces paid personal-knowledge databases and architecture/timeline GUIs with plain Markdown under Git and a deterministic local SQLite FTS5 index (`.2mod1/index.sqlite3`).
- **No local GPU weight server:** Requires no 70B+ local model weights or background inference daemons.
- **No global dotfile sprawl:** Writes nothing to, and reads nothing by default from, `~/.claude/` or `~/.gemini/`. Everything stays workspace-scoped.
