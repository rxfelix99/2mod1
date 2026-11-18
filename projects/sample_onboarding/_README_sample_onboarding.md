<!-- DTG: 202611180928 -->
<!-- template: 2mod1-v1 -->
# Project: sample_onboarding

**Goal:** Verify a clean `2mod1` workspace setup, sentinel loading, and project lifecycle (`open-project` → `close-project`).

## Properties
| Key | Value |
|---|---|
| arc | none |
| lifecycle | ::current |
| status | ::current — next step: `S0`. |
| code_home | `.` |
| precursors | none |
| successors | none |
| acceptance | `verify-install.py` exits `0`, FTS5 index queries return results, and `S0` closes cleanly via `close-project.py`. |

## Artifacts
- [_README_sample_onboarding.md](_README_sample_onboarding.md): orientation document
- [sample_onboarding_plan.md](sample_onboarding_plan.md): requirements and step index
- [sample_onboarding_sbs.md](sample_onboarding_sbs.md): unexecuted console procedures
- [sample_onboarding_log.md](sample_onboarding_log.md): execution history
