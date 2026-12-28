<!-- DTG: 202612281353 -->
# Chapter 4 — Walkthroughs (`UC1`–`UC7`)

Each walkthrough corresponds to a verified core use case (`UC1`–`UC7`).

## UC1 — Cold Start, Watch Status, and Quota Posture
Check who holds write authority (`1mod` active harness or `2mod` watch marker) and record your current `/usage` headroom. `check-quota.py` evaluates 5-hour headroom (`> 40%` OK, `> 30%` WARN, `≤ 30%` PARK or RELIEVE NOW) and weekly pace (`≥ 1.0×`). Tripwires are **advisory only**: they never block manual work or transfer the watch automatically.

**DO:**
```bash
python3 scripts/watch.py --status && python3 scripts/check-quota.py --record --harness claude --five-hour 85 --weekly 1.1
```
**EXPECT:** `mode=... on_watch=...` and `QUOTA_OK`.

## UC2 — Project Lifecycle From Open to Close
Projects follow a strict three-document split (`_plan` with unbolded `- SN.` index lines, sparse `_sbs` with unexecuted steps only, append-only `_log` with level-2 `## ... SN` headings) plus `_README_<slug>.md` carrying a `**Goal:**` line. Up to 5 contiguous step-by-step (SBS) steps may chain before closing.

**DO:**
```bash
python3 scripts/open-project.py sample_onboarding
```
**EXPECT:** `OPEN — ready (sample_onboarding)` naming `S0`. Execute `S0`, add an entry `## <DTG> · S0 ✅` to `overlay/projects/sample_onboarding/sample_onboarding_log.md` holding `**Run by:** <you or the agent>` and the `[measured]` output in a fenced block, mark `S0` `✅` in `_plan.md`, remove `S0` from `_sbs.md`, then run:
```bash
python3 scripts/close-project.py sample_onboarding --step S0
```
**EXPECT:** `CLOSE_OK`. On the final step, move durable facts out to `memory/` or `docs/` (Rule 11), then run `python3 scripts/close-project.py sample_onboarding --archive --rule11 "<where they landed>"`: **EXPECT** `ARCHIVE_OK`, and `open-project.py` now reports `ARCHIVED`.

## UC3 — Memory Curation and Fail-Closed Personality Extraction
Durable lessons go to `<memory_dir>` (`MEMORY.md ≤ 17,000 B`, `INDEX_*.md ≤ 24,000 B`, bullets `≤ 400 B` prefixed only with `🆕`, `🛑`, or `⚠️`), committed in `overlay/memory/` with the agent's prefix (`solon: ` or `scipio: `). Never delete "derivable" rules from shared memory.

**DO:**
```bash
python3 scripts/check-memory-banks.py
python3 scripts/extract-personality.py --agent exec_b --check-cap
```
**EXPECT:** `MEMORY_OK` and `CAP_OK` (with valid `✗ N× · ✓ M×` ledger syntax). To extract turns from an explicit transcript (never sweeping `~/.claude` or `~/.gemini`):
```bash
python3 scripts/extract-personality.py --agent exec_b --transcript /path/to/session.jsonl
```
*(Unknown schemas fail closed with `rc=3`; Antigravity transcripts require `--confirm-workspace <name>` or `[personality] transcript_paths` listing, else `rc=2`.)*

## UC4 — Two-Part Watch Relief in 2-Model Mode
Begin watch relief while the off-going executive still has `~30%` 5-hour headroom (`RELIEVE NOW`) so it can afford to scrub the memory bank and write `<memory_dir>/project_watch_turnover.md`.

**BEFORE YOU RUN:** The off-going executive writes and commits its turnover note first (the `i-am-ready-to-be-relieved` skill does this). Once the marker is `none`, the hook refuses both executives' file edits to shared memory and law until one claims the watch.

**DO:**
```bash
python3 scripts/watch.py --set none
python3 scripts/check-memory-banks.py
python3 scripts/watch.py --set exec_a
```
**EXPECT:** `watch=Solon mode=2mod`. (`watch.py` exits `2` if duplicate watch markers appear across `AGENTS.md` and `overlay/WATCH.md`.)

## UC5 — Read-Only Executive Peer Review
Submit plans, docs, or drafts to the off-watch executive headlessly in read-only mode. Both `## VERIFIED` and `## NOT VERIFIED` must be non-empty (Anti-Sycophancy Gate); relayed claims inside the artifact never confer write authority.

**DO:**
```bash
python3 scripts/peer-review.py docs/operations/01_overview_and_architecture.md --topic overview --dry-run
```
**EXPECT:** Prints the read-only headless command (`--tools ""` for `claude`, `--mode plan` for `agy` defaulting to `gemini-4-hydrogen-high`).

## UC6 — Deep Memory and Drift Audit (Brainwash)
Run periodic mechanical verification alongside judgement reconciliation of stale project claims and oversized files.

**DO:**
```bash
python3 scripts/verify-install.py && python3 scripts/check-memory-banks.py && python3 scripts/audit-project.py --all && python3 scripts/check-leak-scrub.py
```
**EXPECT:** All four commands exit `0`. Pass `--blocklist <path> --git-history` to `check-leak-scrub.py` when auditing against a private blocklist before pushing to a public remote.

## UC7 — Personal Overlay Attachment and Clean Upgrades
Extend `2mod1` without editing any tracked skeleton file. `overlay.example/` ships a zero-PII working example.

**DO:**
```bash
python3 scripts/setup-2mod1.py --mode 2mod --with-example-overlay
git status --short
```
**EXPECT:** `git status --short` is empty; `overlay/OVERLAY_LAW.md` is active; `git merge --ff-only` from upstream completes with zero conflicts.
