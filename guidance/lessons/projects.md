<!-- lesson: projects -->
id: projects
dtg: 202612311526
title: Projects, steps and the log
order: 70
core: yes
requires: law-and-evidence
topics: project, projects, open-project, close-project, sbs, step, steps, sample_onboarding, capture ladder
objective: The user can open the sample project, run its first step, record the evidence and close the step.
anchors: docs/operations/04_walkthroughs_uc1_to_uc7.md#uc2--project-lifecycle-from-open-to-close, docs/operations/00_what_2mod1_does_for_you.md#03-proportional-ceremony-under-the-capture-ladder-and-rule-11, docs/operations/05_getting_to_know_2mod1.md#stage-4--guided-project-walkthrough-on-sample_onboarding
check: python3 scripts/close-project.py sample_onboarding --step S0
done_when: the check exits 0 (S0 is logged, marked done in the plan and gone from the SBS)
commands: /open-project {slug}; /close-project {slug}; python3 scripts/close-project.py {slug} --archive --rule11 "{where}"; python3 scripts/open-project.py {slug}; python3 scripts/close-project.py {slug} --step {step}; python3 scripts/audit-project.py --all

## more
Not every note needs a project. The capture ladder matches ceremony to how long a thing must last:
- Tier 1, capture: scratch notes and quick observations.
- Tier 2, record: bounded work of several steps (a project), durable memory records, ledger entries.
- Tier 3, law: structural rules promoted into `AGENTS.md`, `.agents/rules/` or `docs/`.

A project is four files in `overlay/projects/<slug>/`:
- `_README_<slug>.md`, with a `**Goal:**` line;
- `_plan`, the index of steps, one `- SN.` line each;
- `_sbs`, the step-by-step instructions for the steps not yet run, and only those;
- `_log`, append-only, one `## <DTG> · SN` entry per step, holding a `**Run by:**` line and the step's output in a fenced block.
Steps are named S0, S1 and so on, and never renumbered. Up to 5 steps in a row may run before a close.

**Try it on the sample.** Ask the agent to run `/open-project {slug}` with `sample_onboarding` (or run `python3 scripts/open-project.py {slug}` yourself); it should report `OPEN — ready` and name S0. Run S0. In the log, add the entry `## <DTG> · S0 ✅` with a `**Run by:**` line naming who ran it (you or the agent) and the real output in a fenced block; mark S0 `✅` in the plan and remove it from the SBS. Then close it: `python3 scripts/close-project.py {slug} --step {step}` should print `CLOSE_OK`. It refuses if the `**Run by:**` line, the output, the plan mark or the SBS removal is missing. It checks that evidence is there, not that it is true.

When a project ends (Rule 11), facts that outlive it move into memory or the docs first. Then `python3 scripts/close-project.py {slug} --archive --rule11 "{where}"` says where they landed and archives the project (`ARCHIVE_OK`). `python3 scripts/audit-project.py --all` checks every project.

## some
Capture ladder: notes (tier 1), projects and memory records (tier 2), law (tier 3). A project in `overlay/projects/<slug>/`: `_README` with `**Goal:**`, `_plan` (`- SN.` lines), `_sbs` (unrun steps only), `_log` (append-only `## <DTG> · SN`). Steps are never renumbered; up to 5 may chain. Sample: `/open-project {slug}` with `sample_onboarding` (`OPEN — ready`, S0), run S0, log it with a `**Run by:**` line and the output in a fenced block, mark the plan, remove it from the SBS, then `python3 scripts/close-project.py {slug} --step {step}` (`CLOSE_OK`). Rule 11: durable facts move out before archive. `python3 scripts/audit-project.py --all` checks all.

## less
`_README`/`_plan`/`_sbs`/`_log`; steps never renumbered. `/open-project {slug}`, run, log (`**Run by:**` line, fenced output), mark, then `python3 scripts/close-project.py {slug} --step {step}` (`CLOSE_OK`).
