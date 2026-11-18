<!-- DTG: 202611180934 -->
# Chapter 4 — Walkthroughs (`UC1`–`UC7`)

## UC1 — Cold Start, Watch Check & Quota Posture
**DO:**
```bash
python3 scripts/watch.py --status && python3 scripts/check-quota.py --record --harness claude --five-hour 85 --weekly 1.1
```
**EXPECT:** `mode=... on_watch=...` and `QUOTA_OK`.

## UC2 — Epistemic Project Lifecycle (`open-project` → `close-project`)
**DO:**
```bash
python3 scripts/open-project.py sample_onboarding
```
**EXPECT:** `OPEN — ready (sample_onboarding)` naming `S0`. Execute `S0`, log `[measured]` output in `overlay/projects/sample_onboarding/sample_onboarding_log.md`, mark `S0` `✅` in `_plan.md`, remove `S0` from `_sbs.md`, then run:
```bash
python3 scripts/close-project.py sample_onboarding --step S0
```
**EXPECT:** `CLOSE_OK`.

## UC3 — Memory Curation & Fail-Closed `P1`–`P7` Personality Extraction
**DO:**
```bash
python3 scripts/check-memory-banks.py
python3 scripts/extract-personality.py --agent exec_b --check-cap
```
**EXPECT:** `MEMORY_OK` and `CAP_OK`. To extract turns from a named transcript (never sweeping `~/.claude` or `~/.gemini`):
```bash
python3 scripts/extract-personality.py --agent exec_b --transcript /path/to/session.jsonl
```

## UC4 — Watch Relief Turnover (`2mod` Mode)
**DO:**
```bash
python3 scripts/watch.py --set none
python3 scripts/check-memory-banks.py
python3 scripts/watch.py --set exec_a
```
**EXPECT:** `watch=Solon mode=2mod`.

## UC5 — Read-Only Executive Peer Review (`2mod` Mode)
**DO:**
```bash
python3 scripts/peer-review.py docs/operations/01_overview_and_architecture.md --topic overview --dry-run
```
**EXPECT:** Prints the exact read-only headless command (`--tools ""` for `claude`, `--mode plan` for `agy`).

## UC6 — Deep Memory & Drift Audit (`brainwash`)
**DO:**
```bash
python3 scripts/verify-install.py && python3 scripts/check-memory-banks.py && python3 scripts/audit-project.py --all && python3 scripts/check-leak-scrub.py
```
**EXPECT:** All four commands exit `0`.

## UC7 — Attaching a Personal Overlay & Clean Upstream Upgrade
**DO:**
```bash
python3 scripts/setup-2mod1.py --mode 2mod --with-example-overlay
git status --short
```
**EXPECT:** `git status --short` is empty; `overlay/OVERLAY_LAW.md` is active; `git merge --ff-only` from upstream completes with zero conflicts.
