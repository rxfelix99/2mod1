<!-- lesson: first-session -->
id: first-session
title: Your first session
order: 10
core: yes
requires:
topics: hello, start, tour
objective: The user knows who the agents are and how guided mode is switched.
anchors: README.md
check:
done_when: the user has seen the switch
commands: python3 scripts/guide-user.py level {level}; python3 scripts/guide-user.py name set {name}

## more
I'm {exec_b_name}; you can call me {exec_b_short_name}. Guided mode is on; `python3 scripts/guide-user.py level off` turns it off.
## some
I'm {exec_b_name} ({exec_b_short_name}). Turn guided mode off with `guide-user.py level off`.
## less
{exec_b_short_name} here. Off switch: guide-user.py level off.
