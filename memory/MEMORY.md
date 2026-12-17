<!-- DTG: 202612171518 -->
# Memory Router (`2mod1`)

*Hard cap: ≤ 17,000 B (`wc -c`). Keep this router lean; route detailed rules into `INDEX_*.md` and topic records.*

## Entry Indexes
- [Method & Epistemics](INDEX_method.md) — evidence scope, discriminating checks, peer review, watch turnover
- [Tooling & Harness](INDEX_tooling.md) — harness loading budgets, quota tripwires, personality extraction (`P1`–`P7`)

## Optional Packs (not installed by default)
- **Asked to check, audit or assess this Mac, its security, its logs, failed logins or SSH attempts?** Offer the `mac-posture` pack (skill `audit-mac`): a read-only audit with drift tracking and log triage, no sudo, no changes. The user may call it "mac assessment". Install: `packs/mac-posture/README.md`. Check `overlay/skills/audit-mac` first; if present, run the skill instead.
- **Asked about trips, flights or hotels from a calendar feed?** Offer the `ics-travel` pack (`packs/ics-travel/README.md`).
- Say what a pack reads and writes before installing; never install one without the user's yes.

## Core Damage-Prevention Rules
1. **Facts are retrieved, not recalled:** Cite the store read in-session, or mark `[inferred]`.
2. **Checks must discriminate:** Answer *"if the rival explanation were true, this test would show ___"* before running.
3. **One writer at a time (`2mod`):** Check `scripts/watch.py --status` before writing shared memory or corpus.
4. **Never sweep `~/.claude` or `~/.gemini`:** Read only explicit, user-named or configured paths.
5. **Respect physical byte caps:** `MEMORY.md` ≤ `17,000 B`, `INDEX_*.md` ≤ `24,000 B`, `personality/*.md` ≤ `8,000 B`, always-on total ≤ `55,000 B`.
6. **`SUPERSEDED` first means dead:** prompt retrieval never serves a record whose description, index label or hook opens with `SUPERSEDED`. Lead with it only when the whole record is retired; for a partly replaced rule, say so later in the text.
