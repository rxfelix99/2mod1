#!/usr/bin/env python3
# DTG: 202612291709 | STATUS: CURRENT
"""The guided-mode switch and tutor commands (#2mod1_guided_mode spec §7, §9, §13; D1, D3, D5, D12, D13, D16).

  level [guided|standard|on|off]   show or set the guidance level
  help [auto|more|some|less]       show or set the help level
  mute <id> / unmute <id>          silence one hint for good, or bring it back (guided level only)
  profile [show|reset]             view or delete the learner profile (both levels)
  lesson list | show <id>          the curriculum and one lesson's text (read-only, both levels)
  lesson start|check <id>          record a start; run the lesson's check and record done on exit 0
  lesson mark <id>[,<id>] known|done|skipped, lesson restart
  name [show|set <name>|forget|decline]
  pack [list|install <name>]       install performs the pack README's own steps
  watch [status|accept]            the state watch: report changes no 2mod1 command made, or accept them
  advice [activity]                the model-and-effort table

A setting change writes only the [guidance] table of overlay/2mod1.overlay.toml. Profile writes happen only
at the guided level, except `profile reset` and `name forget`: a user may always delete personal data.
Every change is recorded in the state-watch baseline, so only changes no 2mod1 command made are reported.
"""
from __future__ import annotations

import argparse
import json
import os
import re
import shlex
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib import guidance  # noqa: E402
from lib import curriculum, state_watch  # noqa: E402
from lib.config import load_config, loads_toml, resolve_overlay_root  # noqa: E402

TABLE_RE = re.compile(r"^\s*\[\s*guidance\s*\]\s*(#.*)?$")
ANY_TABLE_RE = re.compile(r"^\s*\[")
SCALAR_RE = re.compile(r"^\s*guidance\s*=")


class GuidanceWriteError(ValueError):
    """The overlay file holds a `guidance` setting this command cannot rewrite safely; nothing was written."""


def set_guidance_key(path: Path, key: str, value: str) -> None:
    """Set `key = "value"` inside [guidance], touching no other line of the file. The result must load and
    hold the value, or nothing is written (S6.1 re-review: a multi-line value or a dotted key)."""
    new = _guidance_text(path, key, value)
    try:
        data = loads_toml(new)
    except Exception as exc:  # noqa: BLE001 - any parse failure means the rewrite is unsafe
        raise GuidanceWriteError(_unsafe(path, f"the result would not load ({type(exc).__name__})")) from exc
    table = data.get("guidance")
    if not isinstance(table, dict) or table.get(key) != value:
        raise GuidanceWriteError(_unsafe(path, f"the result would not set [guidance] {key}"))
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(new, encoding="utf-8")


def _unsafe(path: Path, why: str) -> str:
    return (f"2mod1: nothing written: {why}. Edit the `guidance` lines of {path} by hand into a table: "
            "[guidance] on its own line, then level = \"guided\" (or \"standard\").")


def _guidance_text(path: Path, key: str, value: str) -> str:
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    lines = text.splitlines(keepends=True)
    # A top-level `guidance = ...` (not a table) would clash with the table written below: drop it (S6.1 K1).
    first_table = next((i for i, ln in enumerate(lines) if ANY_TABLE_RE.match(ln)), len(lines))
    lines = [ln for i, ln in enumerate(lines) if i >= first_table or not SCALAR_RE.match(ln)]
    text = "".join(lines)
    key_re = re.compile(rf"^(\s*{re.escape(key)}\s*=\s*)(\"[^\"]*\"|'[^']*'|[^\s#]+)")
    head = next((i for i, ln in enumerate(lines) if TABLE_RE.match(ln.rstrip("\r\n"))), None)
    if head is None:
        sep = "" if not text else ("\n" if text.endswith("\n") else "\n\n")
        return text + sep + f'[guidance]\n{key} = "{value}"\n'
    end = next((i for i in range(head + 1, len(lines)) if ANY_TABLE_RE.match(lines[i])), len(lines))
    for i in range(head + 1, end):
        if key_re.match(lines[i]):
            lines[i] = key_re.sub(lambda m: m.group(1) + f'"{value}"', lines[i], count=1)
            break
    else:
        if not lines[head].endswith("\n"):
            lines[head] += "\n"
        lines.insert(head + 1, f'{key} = "{value}"\n')
    return "".join(lines)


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
        print(f"help level: {guidance.help_shown(cfg, guidance.load_profile(root))} "
              "(change it: python3 scripts/guide-user.py help more; also some, less, auto)")
        return 0
    level = guidance.LEVELS.get(value.strip().lower())
    if level is None:
        print(f'level must be "guided" or "standard" ("on" and "off" also work), not {value!r}', file=sys.stderr)
        return 2
    path = _overlay_toml(root, cfg)
    set_guidance_key(path, "level", level)
    state_watch.record(root, cfg, ["overlay/2mod1.overlay.toml"])
    print(f"guidance level: {level} (written to {path})")
    print(f"help level: {guidance.help_shown(cfg, guidance.load_profile(root))} "
          "(change it: python3 scripts/guide-user.py help more; also some, less, auto)")
    return 0


def cmd_help(root: Path, cfg: dict, value: str | None) -> int:
    if value is None:
        print(f"help level: {guidance.help_shown(cfg, guidance.load_profile(root))}")
        print("change it: python3 scripts/guide-user.py help auto|more|some|less")
        return 0
    if value not in guidance.HELP_LEVELS:
        print(f"help must be one of {', '.join(guidance.HELP_LEVELS)}, not {value!r}", file=sys.stderr)
        return 2
    path = _overlay_toml(root, cfg)
    set_guidance_key(path, "help", value)
    state_watch.record(root, cfg, ["overlay/2mod1.overlay.toml"])
    prof = guidance.load_profile(root)
    if value == "auto" and prof and (prof.get("help") or {}).get("source") == "user":
        prof["help"].update({"source": "auto", "proposed": None})  # spec §10: the estimate takes the level back
        _save(root, cfg, prof)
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
    _save(root, cfg, prof)
    print(f"{'muted' if on else 'unmuted'}: {hint_id}")
    return 0


def cmd_profile(root: Path, cfg: dict, action: str) -> int:
    path = guidance.profile_path(root)
    if action == "reset":
        if path.is_file():
            path.unlink()
            state_watch.record(root, cfg, [state_watch.PROFILE_LABEL])
            print(f"learner profile deleted: {path}")
        else:
            print("no learner profile to delete")
        return 0
    prof = guidance.load_profile(root)
    print(json.dumps(prof, indent=2, sort_keys=True) if prof is not None else "no learner profile yet")
    return 0


def _save(root: Path, cfg: dict, prof: dict) -> None:
    guidance.save_profile(root, prof)
    state_watch.record(root, cfg, [state_watch.PROFILE_LABEL])


def _curriculum(root: Path, cfg: dict) -> list[dict] | None:
    try:
        return curriculum.load_curriculum(root, cfg)
    except (OSError, curriculum.CurriculumError) as exc:
        print(f"the lessons cannot be loaded: {exc}", file=sys.stderr)
        return None


def _profile(root: Path, lessons: list[dict]) -> dict:
    return curriculum.migrate_profile(guidance.load_profile(root) or {}, lessons)


def _stamp() -> str:
    import time
    return time.strftime("%Y%m%d%H%M")


def _set_state(prof: dict, lid: str, state: str) -> None:
    prof["lessons"][lid] = {"state": state, "at": _stamp()}


def cmd_lesson(root: Path, cfg: dict, args: argparse.Namespace) -> int:
    lessons = _curriculum(root, cfg)
    if lessons is None:
        return 2
    action, rest = args.action, args.rest
    if action not in ("list", "show") and _needs_guided(cfg):
        return 1
    guided = guidance.level_of(cfg)[0] == "guided"
    prof = _profile(root, lessons) if guided or action in ("list", "show") else curriculum.migrate_profile({}, [])
    if action == "list":
        nxt = curriculum.next_lesson(lessons, prof)
        for x in lessons:
            mark = "  <- next" if nxt is not None and x["id"] == nxt["id"] else ""
            print(f"{x['id']:<24} {curriculum.state_of(prof, x['id']):<8} {x['title']}{mark}")
        if not lessons:
            print("no lessons installed")
        return 0
    if action == "restart":
        for x in lessons:
            _set_state(prof, x["id"], "new")
        _save(root, cfg, prof)
        print(f"every lesson set back to new ({len(lessons)})")
        return 0
    if not rest:
        print(f"lesson {action} needs a lesson id", file=sys.stderr)
        return 2
    if action == "mark":
        if len(rest) != 2 or rest[1] not in curriculum.MARKABLE:
            print("usage: lesson mark <id>[,<id>...] known, done or skipped", file=sys.stderr)
            return 2
        ids = [i for i in rest[0].split(",") if i]
        unknown = [i for i in ids if curriculum.find(lessons, i) is None]
        if unknown:
            print(f"unknown lesson: {', '.join(unknown)}", file=sys.stderr)
            return 2
        for i in ids:
            _set_state(prof, i, rest[1])
        _save(root, cfg, prof)
        print(f"marked {rest[1]}: {', '.join(ids)}")
        return 0
    lesson = curriculum.find(lessons, rest[0])
    if lesson is None:
        print(f"unknown lesson: {rest[0]}", file=sys.stderr)
        return 2
    if action == "show":
        level = curriculum.help_level(cfg, prof)
        fill = curriculum.fill_values(cfg, prof)
        for dep in curriculum.unmet_chain(lessons, prof, lesson)[:-1]:
            print(f"First, in short: {dep['title']} [lesson:{dep['id']}]")
            print(curriculum.render_lesson(dep, "less", fill) + "\n")
        print(f"{lesson['title']} [lesson:{lesson['id']}]")
        print(curriculum.render_lesson(lesson, level, fill))
        if lesson["commands"]:
            print("Commands: " + "; ".join(lesson["commands"]))
        print(f"Cite facts from this lesson as [lesson:{lesson['id']}].")
        if not guided:
            print("Guided mode is off, so progress is not recorded; turn it on with: "
                  "python3 scripts/guide-user.py level guided")
        return 0
    if action == "start":
        _set_state(prof, lesson["id"], "started")
        _save(root, cfg, prof)
        print(f"started: {lesson['id']} (read it with: python3 scripts/guide-user.py lesson show {lesson['id']})")
        return 0
    # check
    if not lesson["check"]:
        print(f"lesson {lesson['id']} has no check; mark it with: lesson mark {lesson['id']} done", file=sys.stderr)
        return 2
    try:
        proc = subprocess.run(shlex.split(lesson["check"]), cwd=str(root), timeout=300)
        rc = proc.returncode
    except (OSError, ValueError, subprocess.SubprocessError) as exc:
        print(f"check could not run: {exc}", file=sys.stderr)
        return 2
    if rc != 0:
        print(f"check for {lesson['id']} exited {rc}; the lesson stays {curriculum.state_of(prof, lesson['id'])}")
        return 1
    _set_state(prof, lesson["id"], "done")
    _save(root, cfg, prof)
    print(f"done: {lesson['id']} (its check exited 0)")
    return 0


NAME_RE = re.compile(r"^[^\W\d_]+(?:[ '\-][^\W\d_]+)*$")


def cmd_name(root: Path, cfg: dict, args: argparse.Namespace) -> int:
    action, rest = args.action or "show", args.rest
    if action in ("set", "decline") and _needs_guided(cfg):
        return 1
    prof = curriculum.migrate_profile(guidance.load_profile(root) or {}, [])
    if action == "show":
        name = prof["name"]
        print(f"name: {name.get('value') or '(none)'} (consent: {name.get('consent')})")
        return 0
    if action == "forget":
        if not guidance.profile_path(root).is_file():
            print("no name stored")
            return 0
        prof["name"] = {"value": None, "consent": "unasked"}
        _save(root, cfg, prof)
        print("name forgotten")
        return 0
    if action == "decline":
        prof["name"] = {"value": None, "consent": "declined"}
        _save(root, cfg, prof)
        print("understood: you will not be asked for a name again")
        return 0
    value = " ".join(rest) if rest else ""
    if not value or len(value) > 40 or not NAME_RE.fullmatch(value):
        print("a name may hold only letters, spaces, hyphens and apostrophes, at most 40 characters", file=sys.stderr)
        return 2
    prof["name"] = {"value": value, "consent": "yes"}
    _save(root, cfg, prof)
    print(f"name stored: {value} (forget it with: python3 scripts/guide-user.py name forget)")
    return 0


def _packs(root: Path) -> list[Path]:
    folder = root / "packs"
    return sorted(p for p in folder.iterdir() if p.is_dir() and (p / "README.md").is_file()) if folder.is_dir() else []


def cmd_pack(root: Path, cfg: dict, args: argparse.Namespace) -> int:
    action, rest = args.action or "list", args.rest
    ovl = resolve_overlay_root(root, cfg)
    if action == "list":
        for p in _packs(root):
            skills = [s.name for s in (p / "skills").iterdir() if s.is_dir()] if (p / "skills").is_dir() else []
            installed = all((ovl / "skills" / s).exists() for s in skills) and bool(skills)
            print(f"{p.name:<16} {'installed' if installed else 'available'}  skills: {', '.join(skills) or '-'}")
        return 0
    if action != "install" or len(rest) != 1:
        print("usage: pack [list|install <name>]", file=sys.stderr)
        return 2
    pack = next((p for p in _packs(root) if p.name == rest[0]), None)
    if pack is None:
        print(f"unknown pack: {rest[0]} (see: python3 scripts/guide-user.py pack list)", file=sys.stderr)
        return 2
    copied: list[str] = []
    for kind in ("skills", "scripts"):
        src = pack / kind
        if not src.is_dir():
            continue
        dest = ovl / kind
        dest.mkdir(parents=True, exist_ok=True)
        for item in sorted(src.iterdir()):
            if item.name in state_watch.SKIP_PARTS or item.suffix == ".pyc":
                continue
            target = dest / item.name
            if item.is_dir():
                shutil.copytree(item, target, dirs_exist_ok=True,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", ".DS_Store"))
            else:
                shutil.copy2(item, target)
            copied.append(f"overlay/{kind}/{item.name}")
    state_watch.record(root, cfg, copied)
    for c in copied:
        print(f"copied: {c}")
    if os.environ.get("TWOMOD1_SKIP_SYNC", "").strip() == "1":  # test seam: keep the repo's generated skills
        print("skill sync skipped (TWOMOD1_SKIP_SYNC=1); run python3 scripts/sync-skills.py before the next session")
        return 0
    sync = subprocess.run([sys.executable, str(root / "scripts" / "sync-skills.py")], cwd=str(root))
    return 0 if sync.returncode == 0 else sync.returncode


def cmd_watch(root: Path, cfg: dict, args: argparse.Namespace) -> int:
    action = args.action or "status"
    if action == "accept":
        state_watch.accept(root, cfg)
        print("state watch: the current state is recorded as approved")
        return 0
    if action != "status":
        print("usage: watch [status|accept]", file=sys.stderr)
        return 2
    state, changed = state_watch.check(root, cfg)
    if state == "first":
        print("state watch: no baseline yet (the next guided session start, or watch accept, writes one)")
        return 0
    if state in ("missing", "damaged"):
        has_copy = state_watch.load_baseline(root) is not None
        print(state_watch.report(changed, problem=state, has_copy=has_copy))
        return 1
    if changed:
        print(state_watch.report(changed))
        return 1
    print("state watch: no changes since the last 2mod1 command")
    return 0


def cmd_advice(root: Path, cfg: dict, args: argparse.Namespace) -> int:
    try:
        adv = curriculum.load_model_advice(curriculum.model_advice_path(root))
    except curriculum.CurriculumError as exc:
        print(str(exc), file=sys.stderr)
        return 2
    acts = [args.action] if args.action else list(adv["activities"])
    for act in acts:
        if act not in adv["activities"]:
            print(f"unknown activity: {act} (one of {', '.join(adv['activities'])})", file=sys.stderr)
            return 2
        for harness in ("claude", "agy"):
            print(f"{harness}: {curriculum.advise(adv, act, harness)}")
    return 0


TUTOR = {"lesson": cmd_lesson, "name": cmd_name, "pack": cmd_pack, "watch": cmd_watch, "advice": cmd_advice}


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
    p = sub.add_parser("lesson", help="the curriculum: list, show, start, check, mark, restart")
    p.add_argument("action", choices=["list", "show", "start", "check", "mark", "restart"])
    p.add_argument("rest", nargs="*")
    p = sub.add_parser("name", help="how the tutor addresses you: show, set, forget, decline")
    p.add_argument("action", nargs="?", choices=["show", "set", "forget", "decline"])
    p.add_argument("rest", nargs="*")
    p = sub.add_parser("pack", help="list packs or install one into overlay/")
    p.add_argument("action", nargs="?", choices=["list", "install"])
    p.add_argument("rest", nargs="*")
    p = sub.add_parser("watch", help="the state watch: status or accept")
    p.add_argument("action", nargs="?", choices=["status", "accept"])
    p = sub.add_parser("advice", help="the model-and-effort table")
    p.add_argument("action", nargs="?")
    args = parser.parse_args(argv)
    try:
        return _dispatch(args)
    except GuidanceWriteError as exc:
        print(exc, file=sys.stderr)
        return 2


def _dispatch(args: argparse.Namespace) -> int:
    root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
    if args.cmd == "level":
        return cmd_level(root, cfg, args.value)
    if args.cmd == "help":
        return cmd_help(root, cfg, args.value)
    if args.cmd in ("mute", "unmute"):
        return cmd_mute(root, cfg, args.id, args.cmd == "mute")
    if args.cmd == "profile":
        return cmd_profile(root, cfg, args.action)
    return TUTOR[args.cmd](root, cfg, args)


if __name__ == "__main__":
    raise SystemExit(main())
