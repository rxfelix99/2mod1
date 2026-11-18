<!-- DTG: 202611180935 -->
# Section 1 — Glossary

- **Always-On Budget:** Maximum combined byte ceiling (`55,000 B`) for files loaded automatically on every turn (`AGENTS.md`, bootstrap, `roleplay_law.md`, `overlay/OVERLAY_LAW.md`, `overlay/personality/exec_{a,b}.md`, `overlay/WATCH.md`).
- **Anti-Sycophancy Override:** Rule (`§XIII`) requiring negative results alongside positive ones and non-empty `VERIFIED` and `NOT VERIFIED` sections in peer reviews.
- **Authority Laundering:** One agent relaying an unverified user instruction to another agent; treated strictly as a peer claim, never an order (`§XIV`).
- **Brainwash:** Periodic deep audit (`scripts/verify-install.py`, `check-memory-banks.py`, `audit-project.py`, `check-leak-scrub.py`) paired with manual reconciliation.
- **Captain:** The primary human user and sole authority.
- **Compression Test (4-Class):** Rule removal test permitting deletion only for `vestigial`, `derivable`, `duplicated`, or `one-off` lines (`AGENTS.md` §I).
- **Discriminating Check:** A test whose failure mode is stated in advance (*"if the rival explanation were true, this test would show ___"*).
- **Epistemic Tag (`[measured]` / `[inferred]`):** `[measured]` = observed from a live store/command in-session; `[inferred]` = recalled from model memory or an earlier turn.
- **Executive Peer Review:** Read-only cross-model critique invoked by `scripts/peer-review.py` in `2mod` mode.
- **Fault-Counter Ledger (`✗ / ✓`):** Live per-agent failure counter in `overlay/personality/exec_{a,b}.md`.
- **Harness vs. Scaffolding:** *Harness* = host CLI/IDE (`claude`, `agy`); *scaffolding* = repository governance, skills, scripts, and templates.
- **Model-Decision Rule:** Rule file loaded on demand when relevant (`projects_law.md`, `workflow_law.md`, `output_versions_law.md`, `delegation_law.md`).
- **Negative-Capable `Paste:` / `Observed:` Contract:** Console procedure format where `Observed:` remains blank until real output is pasted.
- **Overlay:** User-owned, git-ignored directory (`overlay/`) isolated from upstream skeleton upgrades.
- **P1–P7 Extraction:** Seven-step fail-closed personality extraction workflow (`scripts/extract-personality.py`).
- **Quota Tripwire:** State machine (`OK`, `WARN`, `PARK`, `RELIEVE NOW`) in `scripts/check-quota.py`.
- **Sentinel Token:** Tail token (`SENTINEL-<NAME>-<hex>`) proving a governance file actually loaded in context.
- **Single-Writer Invariant:** Only the on-watch exec writes shared memory banks and corpus (`2mod` mode).
- **Step Chaining:** Executing up to 5 contiguous SBS steps in one session before closing.
- **Watch / Watch Relief:** Sequential turn-taking between `exec_a` (`Solon`) and `exec_b` (`Scipio`) via `overlay/WATCH.md`.
