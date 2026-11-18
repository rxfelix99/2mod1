<!-- DTG: 202611180928 -->
# Example Overlay Law (`overlay.example/`)

This file demonstrates how a user overlay extends `AGENTS.md` without modifying any tracked skeleton file.
- **Domain Rule Example:** Record architecture decisions in `overlay/memory/` before modifying scripts.
- **Upgrade Hygiene:** Upstream `git merge --ff-only` updates never touch `overlay/`.

Load sentinel (probe only; keep as the last line): SENTINEL-OVERLAY-2mod1ex1
