#!/usr/bin/env python3
# DTG: 202612171555 | STATUS: CURRENT
"""The guided-mode switch (#2mod1_guided_mode spec §7, D1, D3, D5, D12).

  level [guided|standard|on|off]   show or set the guidance level
  help [auto|more|some|less]       show or set the help level
  mute <id> / unmute <id>          silence one hint for good, or bring it back (guided level only)
  profile [show|reset]             view or delete the learner profile (both levels)

A setting change writes only the [guidance] table of overlay/2mod1.overlay.toml, creating the table (or the
file) when absent; every other byte of the file is left as it was. The tutor's subcommands (lesson, pack,
name, watch) arrive with the tutor.
"""
from __future__ import annotations

import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import guidance  # noqa: E402
from lib.config import load_config, resolve_overlay_root  # noqa: E402

TABLE_RE = re.compile(r"^\s*\[\s*guidance\s*\]\s*(#.*)?$")
ANY_TABLE_RE = re.compile(r"^\s*\[")


def set_guidance_key(path: Path, key: str, value: str) -> None:
    """Set `key = "value"` inside [guidance], touching no other line of the file."""
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    lines = text.splitlines(keepends=True)
    key_re = re.compile(rf"^(\s*{re.escape(key)}\s*=\s*)(\"[^\"]*\"|'[^']*'|[^\s#]+)")
    head = next((i for i, ln in enumerate(lines) if TABLE_RE.match(ln.rstrip("\r\n"))), None)
    if head is None:
        sep = "" if not text else ("\n" if text.endswith("\n") else "\n\n")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text + sep + f'[guidance]\n{key} = "{value}"\n', encoding="utf-8")
        return
    end = next((i for i in range(head + 1, len(lines)) if ANY_TABLE_RE.match(lines[i])), len(lines))
    for i in range(head + 1, end):
        if key_re.match(lines[i]):
            lines[i] = key_re.sub(lambda m: m.group(1) + f'"{value}"', lines[i], count=1)
            break
    else:
        if not lines[head].endswith("\n"):
            lines[head] += "\n"
        lines.insert(head + 1, f'{key} = "{value}"\n')
    path.write_text("".join(lines), encoding="utf-8")


def _overlay_toml(root: Path, cfg: dict) -> Path:
    return resolve_overlay_root(root, cfg) / "2mod1.overlay.toml"


def cmd_level(root: Path, cfg: dict, value: str | None) -> int:
    if value is None:
        level, warning = guidance.level_of(cfg)
        if warning:
            print(warning, file=sys.stderr)
        other = "standard" if level == "guided" else "guided"
        print(f"guidance level: {level}")
        print(f"change it: python3 scripts/guide-user.py level {other}")
        return 0
    level = guidance.LEVELS.get(value.strip().lower())
    if level is None:
        print(f'level must be "guided" or "standard" ("on" and "off" also work), not {value!r}', file=sys.stderr)
        return 2
    path = _overlay_toml(root, cfg)
    set_guidance_key(path, "level", level)
    print(f"guidance level: {level} (written to {path})")
    return 0


def cmd_help(root: Path, cfg: dict, value: str | None) -> int:
    if value is None:
        print(f"help level: {cfg.get('guidance', {}).get('help', 'auto')}")
        print("change it: python3 scripts/guide-user.py help auto|more|some|less")
        return 0
    if value not in guidance.HELP_LEVELS:
        print(f"help must be one of {', '.join(guidance.HELP_LEVELS)}, not {value!r}", file=sys.stderr)
        return 2
    path = _overlay_toml(root, cfg)
    set_guidance_key(path, "help", value)
    print(f"help level: {value} (written to {path})")
    return 0


def _needs_guided(cfg: dict) -> bool:
    if guidance.level_of(cfg)[0] != "guided":
        print("guided mode is off, so nothing is stored; turn it on with: python3 scripts/guide-user.py level guided",
              file=sys.stderr)
        return True
    return False


def cmd_mute(root: Path, cfg: dict, hint_id: str, on: bool) -> int:
    if _needs_guided(cfg):
        return 1
    if not guidance.ID_RE.match(hint_id):
        print(f"a hint id looks like kind.name (topic.ics-travel), not {hint_id!r}", file=sys.stderr)
        return 2
    prof = guidance.load_profile(root) or guidance.new_profile()
    mutes = [m for m in prof.get("muted", []) if isinstance(m, str)]
    if on and hint_id not in mutes:
        mutes.append(hint_id)
    if not on:
        mutes = [m for m in mutes if m != hint_id]
    prof["muted"] = mutes
    guidance.save_profile(root, prof)
    print(f"{'muted' if on else 'unmuted'}: {hint_id}")
    return 0


def cmd_profile(root: Path, action: str) -> int:
    path = guidance.profile_path(root)
    if action == "reset":
        if path.is_file():
            path.unlink()
            print(f"learner profile deleted: {path}")
        else:
            print("no learner profile to delete")
        return 0
    prof = guidance.load_profile(root)
    print(json.dumps(prof, indent=2, sort_keys=True) if prof is not None else "no learner profile yet")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Switch guided mode on or off and manage its hints.")
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("level", help="show or set the guidance level")
    p.add_argument("value", nargs="?")
    p = sub.add_parser("help", help="show or set the help level")
    p.add_argument("value", nargs="?")
    for name in ("mute", "unmute"):
        p = sub.add_parser(name, help=f"{name} one hint by id")
        p.add_argument("id")
    p = sub.add_parser("profile", help="show or delete the learner profile")
    p.add_argument("action", nargs="?", choices=["show", "reset"], default="show")
    args = parser.parse_args(argv)

    root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
    if args.cmd == "level":
        return cmd_level(root, cfg, args.value)
    if args.cmd == "help":
        return cmd_help(root, cfg, args.value)
    if args.cmd in ("mute", "unmute"):
        return cmd_mute(root, cfg, args.id, args.cmd == "mute")
    return cmd_profile(root, args.action)


if __name__ == "__main__":
    raise SystemExit(main())
