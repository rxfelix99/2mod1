---
name: feedback_credential_hygiene
description: "A config survey prints key names, never values; redact by pattern; verify tokens by a non-secret claim; on exposure, report and rotate."
---
<!-- DTG: 202612041359 -->
# Credential Hygiene for Agents

1. **A config survey prints key names, types and value lengths, never values.** A redaction keyed on file names misses the file nobody listed; redact by pattern (`token`, `key`, `secret`, `password`, `Authorization`, `Bearer`).
2. **Deny reads on credential paths in two places:** `.claude/settings.json` `permissions.deny` and `[hard_stops].protected_read_paths`. Harness config that must hold a token stays mode `600`.
3. **Verify a token by a non-secret claim** (owner, issue date), never by echoing it.
4. **If a secret prints anyway:** tell the user at once, name the credential and where it went, recommend rotation, and never quote it again.
