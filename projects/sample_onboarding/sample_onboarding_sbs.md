<!-- DTG: 202611180928 -->
# Project SBS: sample_onboarding

## S0 — Verify Installation & FTS5 Search
**Run on:** Scipio · Medium (Solon: Medium)

**BEFORE YOU RUN:** Confirm `python3 scripts/setup-2mod1.py` has been run in this workspace.
**DO:**
```bash
python3 scripts/verify-install.py && python3 scripts/index-store.py --search "epistemic"
```
**EXPECT:** `verify-install.py` exits `0` (all sentinels and byte caps OK), and `index-store.py` returns matching Markdown records. A non-zero exit or missing sentinel fails `S0`.
**Paste:** Output of `verify-install.py` and the top search hit from `index-store.py`.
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
