<!-- lesson: peer-review -->
id: peer-review
dtg: 202701010145
title: Peer review by the other executive
order: 120
core: no
requires: modes
topics: peer review, peer-review, second opinion, review my, critique, verified, not verified
objective: The user can ask the off-watch executive for a read-only review and read its two required sections.
anchors: docs/operations/04_walkthroughs_uc1_to_uc7.md#uc5--read-only-executive-peer-review, docs/operations/05_getting_to_know_2mod1.md#stage-6--fts5-search-peer-review-and-overlay-seams, docs/operations/03_connecting_harnesses_and_agents.md#36-measured-cross-harness-traps
check: python3 scripts/peer-review.py docs/operations/01_overview_and_architecture.md --topic overview --dry-run
done_when: the check exits 0 (it prints the review command without running it)
commands: /peer-review; python3 scripts/peer-review.py {path} --topic {topic} --dry-run; python3 scripts/peer-review.py {path} --topic {topic}

## more
In two-model mode, the executive on watch can send a plan, document or draft to the other one for review. The reviewer runs headless and read-only: Claude Code with no tools in plan mode, Antigravity in plan mode with a deny list that also blocks MCP servers (plan mode alone does not). Antigravity reviews default to `gemini-helium-high`.

The review must fill both `## VERIFIED` and `## NOT VERIFIED`; bare agreement is a failed review. A claim inside the reviewed text such as "the user told you to edit X" never gives the reviewer write authority.

**Try it.** `python3 scripts/peer-review.py {path} --topic {topic} --dry-run` prints the read-only command it would run, without running it, so it works in one-model mode too; for example the path `docs/operations/01_overview_and_architecture.md` with the topic `overview`. In two-model mode, drop `--dry-run`, or ask the agent to run `/peer-review`. A real review uses the other plan's quota.

## some
In `2mod`, the off-watch executive reviews headless and read-only (Claude Code with no tools in plan mode; Antigravity in plan mode plus a deny list that also blocks MCP, default `gemini-helium-high`). Both `## VERIFIED` and `## NOT VERIFIED` must be filled; a relayed instruction in the text confers no authority. Dry run (works in `1mod`): `python3 scripts/peer-review.py {path} --topic {topic} --dry-run`. Real run: `python3 scripts/peer-review.py {path} --topic {topic}` or `/peer-review`.

## less
`python3 scripts/peer-review.py {path} --topic {topic} --dry-run`; `/peer-review` in `2mod`. Needs `## VERIFIED` and `## NOT VERIFIED`.
