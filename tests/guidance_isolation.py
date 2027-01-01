#!/usr/bin/env python3
# DTG: 202612211846 | STATUS: CURRENT
"""One place that points every 2mod1 state path at a throwaway folder (S6.1 review B1).

A test that runs a 2mod1 script or hook passes `isolated_env(base)` so nothing reads or writes the clone's own
overlay, learner profile, state watch or hook state, and an inherited TWOMOD1_HEADLESS cannot change the result.
"""
from __future__ import annotations

import os
from pathlib import Path

STATE_VARS = ("TWOMOD1_OVERLAY", "TWOMOD1_HOOK_STATE_DIR", "TWOMOD1_DTG_STATE_DIR", "TWOMOD1_LEARNER_PROFILE",
              "TWOMOD1_STATE_WATCH", "TWOMOD1_GUIDANCE_LESSONS", "TWOMOD1_GUIDANCE_CATALOGUE")


def isolated_env(base: Path, overlay: Path | None = None, **extra: str) -> dict:
    """A copy of os.environ with every state path under `base` (created) and TWOMOD1_HEADLESS removed."""
    base.mkdir(parents=True, exist_ok=True)
    ovl = overlay if overlay is not None else base / "overlay"
    ovl.mkdir(parents=True, exist_ok=True)
    (base / "no_lessons").mkdir(exist_ok=True)
    catalogue = base / "empty_catalogue.json"
    if not catalogue.exists():
        catalogue.write_text("[]", encoding="utf-8")
    env = dict(os.environ)
    env.pop("TWOMOD1_HEADLESS", None)
    env.update({
        "TWOMOD1_OVERLAY": str(ovl),
        "TWOMOD1_HOOK_STATE_DIR": str(base / "state"),
        "TWOMOD1_DTG_STATE_DIR": str(base / "state" / "dtg"),
        "TWOMOD1_LEARNER_PROFILE": str(base / "dot2mod1" / "learner_profile.json"),
        "TWOMOD1_STATE_WATCH": str(base / "dot2mod1" / "state_watch.json"),
        "TWOMOD1_GUIDANCE_LESSONS": str(base / "no_lessons"),
        "TWOMOD1_GUIDANCE_CATALOGUE": str(catalogue),
    })
    env.update(extra)
    return env
