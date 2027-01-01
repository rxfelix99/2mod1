<!-- lesson: overlay-basics -->
id: overlay-basics
title: Your overlay
order: 20
core: yes
requires: first-session
topics: overlay, override, customize
objective: The user can say what lives in overlay/ and change one setting there.
anchors: docs/reference/03_configuration_2mod1_toml.md
check: python3 -c "raise SystemExit(0)"
done_when: check exits 0
commands: python3 scripts/guide-user.py level {level}; python3 scripts/verify-install.py

## more
OVERLAY-MORE The overlay file `overlay/2mod1.overlay.toml` holds your settings; upgrades never touch it.
## some
OVERLAY-SOME `overlay/2mod1.overlay.toml` holds your settings.
## less
OVERLAY-LESS overlay/2mod1.overlay.toml: your settings.
