<!-- lesson: model-effort -->
id: model-effort
dtg: 202701010145
title: Which model and effort
order: 40
core: yes
requires: first-session
topics: which model, model and effort, effort, sonnet, opus, haiku, helium, hydrogen, neon, carbon, switch model
objective: The user can get the recommended model and effort for an activity and switch with the harness's own command.
anchors: docs/operations/03_connecting_harnesses_and_agents.md#35-model-and-effort-tier-discipline
check:
done_when: the user has switched once or says they know how; the user marks it with lesson mark model-effort done or known
commands: python3 scripts/guide-user.py advice {activity}; /model {model}; /effort {effort}; claude --model {model}; agy --model {model}

## more
Match the reasoning cost to the risk of the task. Planning, architecture and reviews get a higher tier; routine execution and hygiene a standard one. Project steps record the choice on a `**Run on:**` line.

Get the recommendation for an activity (`explore`, `setup` or `plan`): `python3 scripts/guide-user.py advice {activity}`. It prints the first choice and a fallback for each harness, and the command that switches.

How to switch:
- Claude Code: in session, `/model {model}` and then `/effort {effort}`; or at launch, `claude --model {model}`.
- Antigravity: the model is chosen at launch, `agy --model {model}`; the effort in session, `/effort {effort}`.

The agent cannot change its own model; you do it. It states the current model only from what the session reports, never from its own guess, because models misstate their own effort.

Switching models in the middle of a session can throw away the prompt cache on some harnesses, so switch at step boundaries. On Antigravity, Helium is included in every plan, while Neon and Carbon need a paid Google AI Pro plan, an eligible device trial or Ultra; all Gemini models draw on one shared quota.

## some
Higher tier for planning and reviews, standard for routine work; steps record it on `**Run on:**`. Recommendation: `python3 scripts/guide-user.py advice {activity}` (`explore`, `setup`, `plan`). Claude Code: `/model {model}`, `/effort {effort}`, or `claude --model {model}`. Antigravity: `agy --model {model}` at launch, `/effort {effort}` in session. Switch at step boundaries (cache). The agent never guesses its current model.

## less
`python3 scripts/guide-user.py advice {activity}`. Claude Code `/model {model}`, `/effort {effort}`; Antigravity `agy --model {model}`, `/effort {effort}`. Switch at step boundaries.
