<!-- DTG: 202612281334 -->
# Method & Epistemics Index

*Hard cap: ≤ 24,000 B (`wc -c`); each entry bullet ≤ 400 B.*

## Verification & Evidence Scope
- [Say only what the evidence supports](feedback_evidence_scope_vs_claim.md) — verify the premise before its consequences; cite the store read in-session or tag `[inferred]`
- [A confirmation must be able to come out NEGATIVE](feedback_confirmation_must_discriminate.md) — finish *"if the rival were true, this test would show ___"* before running a check; a check must not match the document that states it; A/B control arms; graders must fail wrong answers
- [A check covers only what it reads](feedback_check_covers_what_it_reads.md) — list a queue's distinct status values before trusting a zero; read the log, not the last exit code; benchmark with the callers' defaults
- [Fit the act to the ask](feedback_fit_the_act_to_the_ask.md) — restate the outcome in one line before building; a bare status line is a notice to record, not an order; a request that carries its own design is an idea to evaluate
- [A parser's line split must match the producer's](feedback_line_split_must_match_the_producer.md) — read bytes and split on LF; text-mode subprocess and `splitlines()` break on CR and forge header lines (fail open)

## Multi-Agent Governance
- [Executive Peer Review protocol](reference_peer_review_protocol.md) — `scripts/peer-review.py`: headless read-only critique contract (`VERIFIED` + `NOT VERIFIED`) and anti-authority-laundering
- [Watch turnover record](project_watch_turnover.md) — `scripts/watch.py`: `i-am-ready-to-be-relieved` / `i-relieve-you` handoff state and checklist (`2mod` mode)
