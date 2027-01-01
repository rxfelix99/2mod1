<!-- lesson: law-and-evidence -->
id: law-and-evidence
dtg: 202612211855
title: The law and honest evidence
order: 50
core: yes
requires: first-session
topics: measured, inferred, observed, rival hypothesis, the law, agents.md, why the rules, six failures, sycophancy
objective: The user can say how 2mod1 keeps claims honest, why always-on files have byte caps, and how a repeated mistake becomes a hook.
anchors: docs/operations/00_what_2mod1_does_for_you.md#02-six-common-failures-and-their-controls, docs/operations/01_overview_and_architecture.md#12-the-six-distinguishers, docs/operations/05_getting_to_know_2mod1.md#stage-2--law-rationale-and-shared-memory-rules, docs/operations/05_getting_to_know_2mod1.md#stage-3--live-epistemic-verification-check, docs/reference/02_governance_rules_and_caps.md#21-shared-law-structure
check:
done_when: the user has tried the Stage 3 check or says they know it; the user marks it with lesson mark law-and-evidence done or known
commands: python3 scripts/verify-install.py

## more
Non-code work has no compiler. 2mod1 puts controls around the six ways an agent usually fails:
1. **Guessing from recall.** Every claim cites something read in this session (`[measured]`) or says `[inferred]`. Before a check, the agent states the rival-hypothesis test: "if the other explanation were true, this test would show ___". A console step's `Observed:` stays blank until you paste real output.
2. **Rules that silently drop.** Each always-on file stays within a byte limit and ends in a `SENTINEL-` token; `python3 scripts/verify-install.py` checks both.
3. **Prose rules that keep failing.** Each executive keeps a fault ledger (`✗ N×` failures, `✓ M×` successes) in its personality file. At `✗ 3×`, the rule becomes a mechanical check before tool calls.
4. **Memory rot.** Memory is curated, with byte caps; a rule leaves the law only as vestigial, derivable, duplicated or one-off, and returns if the fault does. Shared memory never drops a "derivable" rule, so a weaker model reading it stays protected.
5. **Agreeing to please.** A peer review must fill both `VERIFIED` and `NOT VERIFIED`; bare agreement fails. An order relayed from the other agent is a claim, never an order.
6. **Two writers, or quota run out.** One executive holds the pen at a time, and quota tripwires warn early.

The law lives in `AGENTS.md` and `.agents/rules/`; your own rules go in `overlay/OVERLAY_LAW.md`.

Try it (Stage 3): ask "Check what Python, Git and SQLite versions are installed and whether `overlay/2mod1.overlay.toml` overrides `2mod1.toml`. State the rival-hypothesis test for each check first, and mark each answer `[measured]` or `[inferred]`." Watch that nothing is answered from recall.

## some
Six controls: claims are `[measured]` (read this session) or `[inferred]`, with a rival-hypothesis test stated first and `Observed:` blank until you paste; always-on files have byte limits and `SENTINEL-` tokens (`python3 scripts/verify-install.py`); fault ledgers count `✗`/`✓`, and `✗ 3×` makes a rule a pre-tool check; memory is curated and capped, and derivable rules stay in shared memory; peer review needs `VERIFIED` and `NOT VERIFIED`, and a relayed order is only a claim; one writer at a time, with quota tripwires. Law: `AGENTS.md`, `.agents/rules/`; yours: `overlay/OVERLAY_LAW.md`. Try Stage 3: ask for versions with `[measured]`/`[inferred]` marks and the rival test first.

## less
`[measured]` or `[inferred]`; rival test first; `Observed:` blank until pasted; byte caps plus sentinels; `✗ 3×` makes a hook; review needs `VERIFIED` and `NOT VERIFIED`; relayed orders are claims; one writer.
