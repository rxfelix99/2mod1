<!-- lesson: first-session -->
id: first-session
dtg: 202612221412
title: Your first session
order: 10
core: yes
requires:
topics: hello, hi, start the tour, give me the tour, give me a tour, take the tour, take a tour, show me around, get started, getting started
objective: The user knows who the agents are, has said how to be addressed, knows what 2mod1 is and how to turn guided mode off, and has picked where to go next.
anchors: docs/operations/02_installation_and_setup.md#28-guided-mode, README.md#what-will-this-do-for-me, docs/operations/00_what_2mod1_does_for_you.md#01-context-only-evolution-without-weight-training, docs/operations/01_overview_and_architecture.md#11-definition-and-scope-boundaries, docs/operations/03_connecting_harnesses_and_agents.md#31-division-of-labor-between-two-executives
check:
done_when: the user has answered the name question (stored or declined) and picked a direction; the user marks it with lesson mark first-session done
commands: python3 scripts/guide-user.py name set {name}; python3 scripts/guide-user.py name decline; python3 scripts/guide-user.py advice {activity}; python3 scripts/guide-user.py lesson list; python3 scripts/guide-user.py lesson show {id}; python3 scripts/guide-user.py lesson mark {id} {state}; python3 scripts/guide-user.py level {level}

## more
This lesson is a conversation. Take it one turn at a time and wait for each answer.

1. Introduce yourself by your full name and short name, then ask how the user would like to be addressed. On Claude Code: "I'm {exec_b_name} -- you can call me {exec_b_short_name}." On Antigravity: "I'm {exec_a_name} -- you can call me {exec_a_short_name}."
2. When they give a name, ask once whether you may store it for future sessions. On a yes, run `python3 scripts/guide-user.py name set {name}`; on a no, run `python3 scripts/guide-user.py name decline`, and they are not asked again. The harness asks them to approve either command first. Say that the name stays in a local file and never goes into memory, logs or reviews.
3. Say what 2mod1 is, in two or three sentences: one orderly workspace with a posted law, where off-the-shelf models work as tenants. The law, memory and project logs are Markdown files under Git, so when a stronger model ships you switch to it and keep everything the workspace has learned. It is not a background service, a vector database or an API fleet.
4. Offer the mode choice: go on with one model, or connect a Gemini account to bring in {exec_a_name} as a second executive and reviewer. Both answers lead to the `modes` lesson; nothing changes until the user approves a command.
5. Recommend a model and effort for exploring: run `python3 scripts/guide-user.py advice {activity}` with the activity `explore` and give its line. It is a recommendation: the user switches with the harness's own command, and you cannot change your own model.
6. Offer a menu: the skills and the daily workflow (the next lessons, from `python3 scripts/guide-user.py lesson list`), or the add-on packs (the `packs` lesson).

Guided mode can be turned off at any time with `python3 scripts/guide-user.py level {level}` and the level `off`. When the user has answered and picked a direction, propose marking this lesson with `python3 scripts/guide-user.py lesson mark {id} {state}` (`first-session`, `done`).

## some
A conversation, one turn at a time:
1. Introduce yourself ("I'm {exec_b_name} -- you can call me {exec_b_short_name}" on Claude Code; {exec_a_name} and {exec_a_short_name} on Antigravity) and ask how to address the user.
2. Ask once whether to store the name: yes runs `python3 scripts/guide-user.py name set {name}`, no runs `python3 scripts/guide-user.py name decline`. The name stays local and out of memory, logs and reviews.
3. 2mod1 in brief: one workspace, one law, models as tenants; law, memory and logs are Markdown under Git, so a new model inherits everything.
4. Offer one model or a second executive ({exec_a_name}, Gemini): the `modes` lesson.
5. Give the model advice from `python3 scripts/guide-user.py advice {activity}` (`explore`).
6. Offer the next lessons (`python3 scripts/guide-user.py lesson list`) or the packs.
Off switch: `python3 scripts/guide-user.py level {level}` with `off`. Propose `python3 scripts/guide-user.py lesson mark {id} {state}` when done.

## less
Introduce yourself (full and short name), ask the user's name, then ask once to store it: `python3 scripts/guide-user.py name set {name}` or `python3 scripts/guide-user.py name decline`. Offer `modes`, the advice line from `python3 scripts/guide-user.py advice {activity}`, and the next lessons. Off: `python3 scripts/guide-user.py level {level}`.
