<!-- DTG: 202612111507 -->
# Project SBS: sample_onboarding

## S0 — Verify Installation & FTS5 Search
**Run on:** Scipio · Medium (Solon: Medium)

**BEFORE YOU RUN:** Confirm `python3 scripts/setup-2mod1.py` has been run in this workspace.
**DO:**
```bash
python3 scripts/verify-install.py && python3 scripts/index-store.py --search "epistemic" | grep -E '^- ([^ ]*/)?memory/INDEX_method[.]md [(]'
```
**EXPECT:** `verify-install.py` exits `0` (all sentinels and byte caps OK), then `grep` prints the result line whose path is `memory/INDEX_method.md`, which shows the index covers the memory bank. A non-zero exit, a missing sentinel, or no line from `grep` fails `S0`; a hit from this project's own files does not count.
**Paste:** Output of `verify-install.py` and the line `grep` printed.
**Observed:**

---

## S1 — Exercise Epistemic Project Closure
**Run on:** Scipio · Medium (Solon: Medium)

**BEFORE YOU RUN:** Ensure `S0` evidence is logged in `sample_onboarding_log.md`.
**DO:**
```bash
python3 scripts/audit-project.py sample_onboarding
```
**EXPECT:** Exit code `0` and `CLEAN` verdict.
**Paste:** Output of `audit-project.py sample_onboarding`.
**Observed:**
