<!-- DTG: 202611221742 -->
# Section 1 — Glossary

- **Always-On Budget:** Maximum combined byte ceiling (`55,000 B`) for files loaded automatically on every turn (`AGENTS.md`, bootstrap, `roleplay_law.md`, `overlay/OVERLAY_LAW.md`, `overlay/personality/exec_{a,b}.md`, `overlay/WATCH.md`), corresponding to Antigravity's ~20,000-token limit at `≤ 3.18 B/token`.
- **Anti-Sycophancy Override:** Rule (`§XIII`) requiring negative results alongside positive ones, independent verification, and non-empty `## VERIFIED` and `## NOT VERIFIED` sections in peer reviews.
- **Authority Laundering:** One agent relaying an unverified user instruction to another agent; treated strictly as a peer claim, never an order (`§XIV`).
- **Brainwash:** Periodic two-half deep audit (`scripts/verify-install.py`, `check-memory-banks.py`, `audit-project.py`, `check-leak-scrub.py`) paired with manual judgement reconciliation.
- **Captain:** The primary human user and sole authority.
- **Capture Ladder (`§X`):** Three-tier ceremony funnel matching effort to durability: Tier 1 (Capture), Tier 2 (Record: project/memory/personality), Tier 3 (Model/Law).
- **Compression Test (4-Class):** Rule-removal test permitting deletion from law/bootstrap files only for `vestigial`, `derivable`, `duplicated`, or `one-off` lines (`AGENTS.md` §I). Class `(b) derivable` never applies to shared `memory_dir`.
- **Derived View / Single Direction of Truth:** An index or summary generated deterministically from an authoritative source (e.g., `.2mod1/index.sqlite3` from Markdown files); never edited by hand.
- **Discriminating Check:** A test whose failure mode is stated in advance (*"if the rival explanation were true, this test would show ___"*).
- **Epistemic Tag (`[measured]` / `[inferred]`):** `[measured]` = observed from a live store/command in-session; `[inferred]` = recalled from model memory or an earlier turn without re-reading.
- **Executive Peer Review:** Read-only cross-model critique invoked by `scripts/peer-review.py` in `2mod` mode.
- **Fault-Counter Ledger (`✗ / ✓`):** Live per-agent failure counter in `overlay/personality/exec_{a,b}.md`; reaching `✗ 3×` triggers graduation from prose into a mechanical hook (`3-✗` rule).
- **Habitation Thesis:** Design pattern (*"a campsite in the woods"*) emphasizing context-only evolution across swappable frontier models with zero weight training.
- **Harness vs. Scaffolding:** *Harness* = host CLI/IDE (`claude`, `agy`); *scaffolding* = repository governance, skills, scripts, memory, and templates.
- **Lay Down the Law:** Primary `2mod1` tagline summarizing workspace-scoped constitutional governance (*two models, one law, one writer at a time*).
- **Model-Decision Rule:** Rule file loaded on demand when relevant (`projects_law.md`, `workflow_law.md`, `output_versions_law.md`, `delegation_law.md`).
- **Negative-Capable `Paste:` / `Record:` / `Observed:` Contract:** Procedure format where `Observed:` remains blank until real console output (`Paste:`) or field observations (`Record:`) are supplied, and failure output is explicitly defined.
- **Overlay:** User-owned, git-ignored directory (`overlay/`) isolated from upstream skeleton upgrades.
- **P1–P7 Extraction:** Seven-step fail-closed personality extraction workflow (`scripts/extract-personality.py`).
- **Quota Tripwire:** Advisory state machine (`OK`, `WARN`, `PARK`, `RELIEVE NOW`) in `scripts/check-quota.py`. Never blocks user commands or switches watch automatically.
- **Rule 11:** Requirement (`projects_law.md` §IV-A) that facts outliving a project move into `memory_dir` or permanent docs before tagging the project `::archive`.
- **Sentinel Token:** Tail token (`SENTINEL-<NAME>-<hex>`) proving a governance file actually loaded in context.
- **Single-Writer Invariant:** Only the on-watch executive writes shared memory banks and corpus (`2mod` mode).
- **Step Chaining:** Executing up to 5 contiguous SBS steps in one session before closing with `close-project.py`.
- **Three Kinds of Agent Memory:** Agentic Data (harness-local, untouched), Personality Data (`overlay/personality/exec_{a,b}.md`), and Shared Memory Banks (`memory_dir`).
- **Watch / Two-Part Watch Relief:** Sequential turn-taking between `exec_a` (`Solon`) and `exec_b` (`Scipio`) via `overlay/WATCH.md` (`i-am-ready-to-be-relieved` → `i-relieve-you`).
