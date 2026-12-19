---
name: feedback_evidence_scope_vs_claim
description: "Verify the premise before its consequences; cite the store read in-session or mark [inferred]."
---
<!-- DTG: 202612181635 -->
# Say Only What the Evidence Supports

1. Finish *"what I observed is ___"* from actual tool output before drawing conclusions.
2. Any factual claim about files, versions, IDs, or state not read in the current session must be tagged `[inferred]`.
3. Never treat a wrapper exit code `0` as proof that the inner payload succeeded without checking the payload's own artifact or output.
4. Keep the source's own modality: a message that says something *will be* sent or done is not a confirmation that it was. Report it as announced until the artifact itself is seen. A user's "done" on a hand edit is announced too: before a test that depends on the edit, read it back (the file's modification time, and a probe that prints only the value's shape and the service's answer, never the value).
