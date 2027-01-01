<!-- lesson: watch-relief -->
id: watch-relief
dtg: 202612311633
title: The watch, quota and relief
order: 110
core: no
requires: modes, memory
topics: watch, on watch, watch relief, relieve, relief, quota, headroom, turnover, who is writing
objective: The user can read who holds the watch and the quota posture, and hand the watch over in two parts.
anchors: docs/operations/04_walkthroughs_uc1_to_uc7.md#uc1--cold-start-watch-status-and-quota-posture, docs/operations/04_walkthroughs_uc1_to_uc7.md#uc4--two-part-watch-relief-in-2-model-mode, docs/reference/02_governance_rules_and_caps.md#23-writer-authority-matrix-agentsmd-i
check: python3 scripts/watch.py --status
done_when: the check exits 0 and the user can say who is on watch
commands: python3 scripts/watch.py --status; /usage; python3 scripts/check-quota.py --record --harness {harness} --five-hour {percent} --weekly {pace}; /i-am-ready-to-be-relieved; /i-relieve-you; python3 scripts/watch.py --set {exec}; python3 scripts/check-memory-banks.py

## more
One executive holds the pen at a time. In one-model mode it is the active harness; in two-model mode it is the executive named in `overlay/WATCH.md`, and only that one writes shared memory and projects. A hook refuses the other one's file edits to shared memory and law; it does not check projects or shell commands. `python3 scripts/watch.py --status` prints the mode and who is on watch.

**Quota.** Read your figures from the harness (`/usage` on Claude Code) and record them: `python3 scripts/check-quota.py --record --harness {harness} --five-hour {percent} --weekly {pace}`. Above 40% of the 5-hour window left is OK, above 30% is WARN, and 30% or less is PARK or RELIEVE NOW; the weekly pace should be 1.0 or more. These tripwires only advise: they never block your work or move the watch by themselves.

**Relief, in two parts.** Start while the off-going executive still has about 30% of its 5-hour window, so it can afford to tidy memory and write the turnover note.
1. The executive on watch runs `/i-am-ready-to-be-relieved`: it scrubs memory, writes the turnover record and sets the watch to none.
2. The other executive runs `/i-relieve-you`: it reads the turnover and takes the watch.
By hand, write and commit the turnover note first: once the watch is none, the hook refuses both executives' edits to shared memory and law. Then run `python3 scripts/watch.py --set {exec}` with `none`, `python3 scripts/check-memory-banks.py`, then `python3 scripts/watch.py --set {exec}` with the oncoming `exec_a` or `exec_b`. `scripts/watch.py` exits 2 if it finds two watch markers.

## some
One writer: the active harness in `1mod`, the executive in `overlay/WATCH.md` in `2mod`; `python3 scripts/watch.py --status`. Quota: read `/usage`, record with `python3 scripts/check-quota.py --record --harness {harness} --five-hour {percent} --weekly {pace}`; over 40% OK, over 30% WARN, 30% or less PARK or RELIEVE NOW; advisory only. Relief at about 30% left: off-going runs `/i-am-ready-to-be-relieved` (watch to none), oncoming runs `/i-relieve-you`. By hand: write and commit the turnover note first (at `none` the hook refuses both executives), then `python3 scripts/watch.py --set {exec}` (`none`), `python3 scripts/check-memory-banks.py`, `python3 scripts/watch.py --set {exec}`.

## less
`python3 scripts/watch.py --status`; `python3 scripts/check-quota.py --record --harness {harness} --five-hour {percent} --weekly {pace}` (40/30% tripwires, advisory). Relief: `/i-am-ready-to-be-relieved`, then `/i-relieve-you`.
