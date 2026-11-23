<!-- DTG: 202611221742 -->
# Chapter 4 — Walkthroughs (`UC1`–`UC7`)

Each walkthrough corresponds to a verified core use case (`UC1`–`UC7`).

## UC1 — Cold Start, Watch Check & Quota Posture
Verify who holds write authority (`1mod` active harness or `2mod` watch marker) and record your current `/usage` headroom. `check-quota.py` evaluates 5-hour (`> 40%` OK, `> 30%` WARN, `≤ 30%` PARK or RELIEVE NOW) and weekly pace (`≥ 1.0×`). Tripwires are **advisory only**—they never block manual work or transfer watch automatically.

**DO:**
```bash
python3 scripts/watch.py --status && python3 scripts/check-quota.py --record --harness claude --five-hour 85 --weekly 1.1
```
**EXPECT:** `mode=... on_watch=...` and `QUOTA_OK`.

## UC2 — Epistemic Project Lifecycle (`open-project` → `close-project`)
Projects follow a strict three-document separation (`_plan` with unbolded `- SN.` index lines, sparse `_sbs` with unexecuted steps only, append-only `_log` with level-2 `## ... SN` headings) plus `_README_<slug>.md` carrying a `**Goal:**` line. Up to 5 contiguous steps may chain before closing.

**DO:**
```bash
python3 scripts/open-project.py sample_onboarding
```
**EXPECT:** `OPEN — ready (sample_onboarding)` naming `S0`. Execute `S0`, paste `[measured]` output into `overlay/projects/sample_onboarding/sample_onboarding_log.md` under `## <DTG> · S0 ✅`, mark `S0` `✅` in `_plan.md`, remove `S0` from `_sbs.md`, then run:
```bash
python3 scripts/close-project.py sample_onboarding --step S0
```
**EXPECT:** `CLOSE_OK`. When closing the final step, move durable facts out to `memory/` or `docs/` (Rule 11) before tagging `::archive`.

## UC3 — Memory Curation & Fail-Closed `P1`–`P7` Personality Extraction
Durable lessons go to `<memory_dir>` (`MEMORY.md ≤ 17,000 B`, `INDEX_*.md ≤ 24,000 B`, bullets `≤ 400 B` prefixed only with `🆕`, `🛑`, or `⚠️`), committed in `overlay/memory/` with your agent's prefix (`solon: ` or `scipio: `). Never delete "derivable" rules from shared memory.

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

## UC4 — Watch Relief Turnover (`2mod` Mode)
Initiate watch relief while the off-going executive still has `~30%` 5-hour headroom (`RELIEVE NOW`) so it can pay for scrubbing the memory bank and writing `<memory_dir>/project_watch_turnover.md`.

**DO:**
```bash
python3 scripts/watch.py --set none
python3 scripts/check-memory-banks.py
python3 scripts/watch.py --set exec_a
```
**EXPECT:** `watch=Solon mode=2mod`. (`watch.py` exits `2` if duplicate watch markers ever appear across `AGENTS.md` and `overlay/WATCH.md`.)

## UC5 — Read-Only Executive Peer Review (`2mod` Mode)
Submit plans, docs, or drafts to the off-watch executive headlessly in read-only mode. Both `## VERIFIED` and `## NOT VERIFIED` must be non-empty (Anti-Sycophancy Gate); relayed claims inside the artifact never confer write authority.

**DO:**
```bash
python3 scripts/peer-review.py docs/operations/01_overview_and_architecture.md --topic overview --dry-run
```
**EXPECT:** Prints the exact read-only headless command (`--tools ""` for `claude`, `--mode plan` for `agy` defaulting to `gemini-4-hydrogen-high`).

## UC6 — Deep Memory & Drift Audit (`brainwash`)
Run periodic mechanical verification paired with judgement reconciliation of stale project claims and oversized files.

**DO:**
```bash
python3 scripts/verify-install.py && python3 scripts/check-memory-banks.py && python3 scripts/audit-project.py --all && python3 scripts/check-leak-scrub.py
```
**EXPECT:** All four commands exit `0`. Pass `--blocklist <path> --git-history` to `check-leak-scrub.py` when auditing against a private blocklist before pushing to a public remote.

## UC7 — Attaching a Personal Overlay & Clean Upstream Upgrade
Extend `2mod1` without editing any tracked skeleton file. `overlay.example/` ships a zero-PII working model.

**DO:**
```bash
python3 scripts/setup-2mod1.py --mode 2mod --with-example-overlay
git status --short
```
**EXPECT:** `git status --short` is empty; `overlay/OVERLAY_LAW.md` is active; `git merge --ff-only` from upstream completes with zero conflicts.
