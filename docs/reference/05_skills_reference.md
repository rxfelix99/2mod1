<!-- DTG: 202611180936 -->
# Section 5 — Canonical Skills Reference

All 8 canonical skills live in `skills/<name>/SKILL.md` (`harness: "both"`) and compile via `scripts/sync-skills.py` into git-ignored `.claude/skills/` and `.agents/skills/`.

| Skill | Mode | Recommended Tier | Reads / Writes |
|---|---|---|---|
| `open-project` | `1mod` / `2mod` | Medium | Reads `projects_dir`; runs `open-project.py` |
| `close-project` | `1mod` / `2mod` | Medium | Updates `_plan`, `_sbs`, `_log`; runs `close-project.py` |
| `remember-session` | `1mod` / `2mod` | Medium | Writes `memory_dir` (`watch.py` gated); optional `P1`–`P7` |
| `i-am-ready-to-be-relieved` | `2mod` | Medium | Scrubs `memory_dir`; sets `WATCH.md` → `none` |
| `i-relieve-you` | `2mod` | Medium | Reads turnover; sets `WATCH.md` → `<agent>` |
| `peer-review` | `2mod` | Medium / High | Invokes `peer-review.py`; writes `reviews_dir` |
| `brainwash` | `1mod` / `2mod` | Medium | Runs `verify-install`, `check-memory-banks`, `audit-project`, `check-leak-scrub` |
| `curate-rules` | `1mod` / `2mod` | Medium | Audits byte caps; applies 4-class compression test |
