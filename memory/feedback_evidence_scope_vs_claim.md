---
name: feedback_evidence_scope_vs_claim
description: "Verify the premise before its consequences; cite the store read in-session or mark [inferred]."
---
<!-- DTG: 202701010128 -->
# Say Only What the Evidence Supports

1. Finish *"what I observed is ___"* from actual tool output before drawing conclusions.
2. Any factual claim about files, versions, IDs, or state not read in the current session must be tagged `[inferred]`.
3. Never treat a wrapper exit code `0` as proof that the inner payload succeeded without checking the payload's own artifact or output. A background task's completion notice reports the wrapper's exit code: a script that refused with a non-zero code was reported as exit 0. End a background payload with `echo "SCRIPT_EXIT $?" >> log` and read that line before reporting.
4. Keep the source's own modality: a message that says something *will be* sent or done is not a confirmation that it was. Report it as announced until the artifact itself is seen. A user's "done" on a hand edit is announced too: before a test that depends on the edit, read it back (the file's modification time, and a probe that prints only the value's shape and the service's answer, never the value).
5. A truncated view supports only "present". A character slice of a record (`[:2500]`) or the first lines of a listing can cut off the very item you are looking for. Before claiming an element or relation is absent, look it up by name and print the full list, with no slice.
6. Before writing "nothing to compare" or "nothing ties them", open the items. A folder's only file, dismissed unread, held the answer. If you did not open it, write "not read".
