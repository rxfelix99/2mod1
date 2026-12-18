<!-- lesson: packs -->
id: packs
title: Packs
order: 30
core: no
requires: overlay-basics
topics: itinerary, pack, packs
objective: The user can list and install a pack.
anchors: packs/ics-travel/README.md
check: python3 -c "raise SystemExit(1)"
done_when: a pack is installed
commands: python3 scripts/guide-user.py pack list; python3 scripts/guide-user.py pack install {pack}

## more
PACKS-MORE Packs add skills; `python3 scripts/guide-user.py pack list` shows them.
## some
PACKS-SOME `guide-user.py pack list` shows packs.
## less
PACKS-LESS pack list, pack install.
