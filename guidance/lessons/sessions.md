<!-- lesson: sessions -->
id: sessions
dtg: 202612211855
title: Several sessions at once
order: 150
core: no
requires: first-session
topics: terminal tab, tabs, concurrent sessions, resume, resume a session, ssh, split pane
objective: The user can run sessions side by side in Terminal tabs and resume a closed one.
anchors: docs/operations/03_connecting_harnesses_and_agents.md#37-running-concurrent-command-line-sessions
check:
done_when: the user has resumed a session or says they know how; the user marks it with lesson mark sessions done or known
commands: claude -c; claude --resume; agy -c; agy --resume {id}

## more
Use one Terminal window with one tab per session; no terminal multiplexer is needed.
1. **Terminal → Shell → New Tab** (`⌘T`) for each session. In each tab, `cd` into your 2mod1 folder and start `claude` or `agy`.
2. **Shell → Edit Title** (`⇧⌘I`) to name each tab after its role and step.
3. **Window → Save Windows as Group…** once; **Window → Open Window Group** restores the layout later.

**View → Split Pane** (`⌘D`) shows a second view of the *same* shell, not a new one, so it cannot hold a second session. Use a tab.

**Resume:** Claude Code, `claude -c` for the most recent conversation or `claude --resume` for a picker; Antigravity, `agy -c` or `agy --resume {id}`. Conversations stay on the Mac that ran them.

Tabs do not change the writer rule: in two-model mode only the executive on watch writes; keep one writing session per project at a time. Over SSH, open one local tab per `ssh` login; if the link drops, reconnect and resume.

## some
One Terminal window, one tab per session (`⌘T`), titled with `⇧⌘I`, saved as a window group. Split Pane (`⌘D`) is the same shell: use a tab. Resume: `claude -c`, `claude --resume`, `agy -c`, `agy --resume {id}`. Only the executive on watch writes; one writing session per project. Over SSH, one tab per login; reconnect and resume.

## less
Tabs, not split panes. `claude -c`, `claude --resume`, `agy -c`, `agy --resume {id}`. One writing session per project.
