<!-- DTG: 202612311526 -->
# Section 5 — Canonical Skills Reference (9 Skills)

All 9 canonical skills live once in `skills/<name>/SKILL.md` (`harness: "both" | "agy" | "claude"`) and compile via `scripts/sync-skills.py` into git-ignored `.claude/skills/` and `.agents/skills/`. Optional harness-specific bodies (`SKILL.agy.md`, `SKILL.claude.md`) override `SKILL.md` body content for that target while keeping one canonical directory.

| Skill | Mode | Recommended Tier | Reads / Writes |
|---|---|---|---|
| `open-project` | `1mod` / `2mod` | Medium | Reads `projects_dir`, `.agents/rules/{projects,workflow}_law.md`; runs `open-project.py`; reconciles `EXECUTED_IN_SBS` rows |
| `close-project` | `1mod` / `2mod` | Medium | Updates `_plan.md` (`✅`), `_sbs.md` (removes `SN`), `_log.md` (`## ... SN`); runs `close-project.py`; on the final step lands durable facts (Rule 11) and runs `close-project.py --archive` |
| `remember-session` | `1mod` / `2mod` | Medium | Verifies `watch.py --check-writer`; writes `<memory_dir>` (`INDEX_*.md` + topic `.md`); runs `extract-personality.py` (`P1`–`P7`) only on explicit request; runs `check-memory-banks.py` |
| `i-am-ready-to-be-relieved` | `2mod` | Medium | Runs `check-memory-banks.py`; writes `<memory_dir>/project_watch_turnover.md` while still on watch; then sets `WATCH.md` → `none` |
| `i-relieve-you` | `2mod` | Medium | Reads turnover and `INDEX_method.md`; runs `check-memory-banks.py` + `verify-install.py`; sets `WATCH.md` → `<agent>` |
| `peer-review` | `2mod` | Medium / High | Reads `delegation_law.md` + `reviews/_peer_review_contract.md`; runs `peer-review.py`; verifies non-empty `VERIFIED`/`NOT VERIFIED` |
| `brainwash` | `1mod` / `2mod` | Medium | Runs `verify-install.py`, `check-memory-banks.py`, `audit-project.py --all`, `check-leak-scrub.py`; reconciles stale projects and oversized files |
| `curate-rules` | `1mod` / `2mod` | Medium | Measures byte sizes via `verify-install.py`; applies four-class compression test (`vestigial`, `derivable`, `duplicated`, `one-off`); moves durable rules to `<memory_dir>` |
| `guidance` | `1mod` / `2mod` | Medium | Guided mode's tutor and switch. Reads lessons with `guide-user.py lesson list` and `lesson show`, and `advice`; cites lessons, manual sections, the README, pack READMEs and `guide-user.py` output; changes settings, the learner profile and packs only through `guide-user.py` and `setup-2mod1.py` under the consent ask |

In `2mod` mode, run the skills that write shared memory or law (`remember-session`, `brainwash`, `curate-rules`) from the exec on watch: `check-hard-stops.py` refuses those file edits to the other one.

## Optional overlay packs

Overlay packs ship tracked under `packs/` and are installed into `overlay/` by copying; they are not canonical skills and nothing loads them until installed. `packs/ics-travel/` (skill `query-travel`) answers itinerary questions from a read-only `.ics` cache: see its `README.md`. `packs/mac-posture/` (skill `audit-mac`) audits this Mac's security posture without changing it, keeps dated records and reports drift: see its `README.md`.
