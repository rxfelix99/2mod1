#!/usr/bin/env python3
# DTG: 202612211834 | STATUS: CURRENT
"""Guided mode's tutor: lessons, the prerequisite graph, progress in the learner profile, pulling a lesson
forward, rendering at a help level, and the model-and-effort table (#2mod1_guided_mode spec §9, §12, §13).

Lesson files are `guidance/lessons/<id>.md` (core) and `<overlay>/guidance/lessons/<id>.md` (overlay,
overriding by id): a `<!-- lesson: <id> -->` line, `key: value` header lines, then `## more`, `## some` and
`## less` sections. `order:` (an integer, default 1000) sets file order; `replaces:` names lessons a split
lesson inherits its state from. Standard library only.
"""
from __future__ import annotations

import json
import os
import re
from pathlib import Path
from typing import Any

from lib.guidance import new_profile, strip_quoted, words_match

STATES = ("new", "offered", "started", "done", "known", "skipped")
MARKABLE = ("known", "done", "skipped")
SATISFIED = ("done", "known")
SECTIONS = ("more", "some", "less")
LESSON_ID_RE = re.compile(r"^[a-z0-9][a-z0-9-]{0,47}$")
HEAD_RE = re.compile(r"^<!--\s*lesson:\s*([^\s]+)\s*-->\s*$")
KEY_RE = re.compile(r"^([a-z_]+):\s?(.*)$")
LIST_KEYS = ("requires", "topics", "anchors", "replaces")
REQUIRED_KEYS = ("id", "title", "requires", "topics", "objective", "anchors", "done_when", "commands")
PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)\}")


class CurriculumError(ValueError):
    """A lesson file or the model-and-effort table that cannot be used; the message names the file."""


# ---- lessons ---------------------------------------------------------------------------------------------

def _split(value: str, sep: str = ",") -> list[str]:
    return [v.strip() for v in value.split(sep) if v.strip()]


def parse_lesson(text: str, source: str) -> dict[str, Any]:
    lines = text.splitlines()
    if not lines or not HEAD_RE.match(lines[0]):
        raise CurriculumError(f"{source}: first line must be <!-- lesson: <id> -->")
    head_id = HEAD_RE.match(lines[0]).group(1)
    meta: dict[str, str] = {}
    sections: dict[str, list[str]] = {}
    current: str | None = None
    for line in lines[1:]:
        m = re.match(r"^##\s+(more|some|less)\s*$", line)
        if m:
            current = m.group(1)
            sections[current] = []
            continue
        if current is not None:
            sections[current].append(line)
            continue
        if not line.strip():
            continue
        km = KEY_RE.match(line)
        if not km:
            raise CurriculumError(f"{source}: header line is not `key: value`: {line[:60]!r}")
        meta[km.group(1)] = km.group(2).strip()
    missing = [k for k in REQUIRED_KEYS if k not in meta]
    if missing:
        raise CurriculumError(f"{source}: missing header keys: {', '.join(missing)}")
    lid = meta["id"]
    if lid != head_id or not LESSON_ID_RE.match(lid):
        raise CurriculumError(f"{source}: id {lid!r} must match the first line and be lowercase-hyphenated")
    absent = [s for s in SECTIONS if not "\n".join(sections.get(s, [])).strip()]
    if absent:
        raise CurriculumError(f"{source}: missing or empty sections: {', '.join(absent)}")
    try:
        order = int(meta.get("order", "1000") or "1000")
    except ValueError as exc:
        raise CurriculumError(f"{source}: order must be an integer") from exc
    lesson: dict[str, Any] = {k: _split(meta.get(k, "")) for k in LIST_KEYS}
    lesson.update({"id": lid, "title": meta["title"], "objective": meta["objective"],
                   "done_when": meta["done_when"], "check": meta.get("check") or None,
                   "core": meta.get("core", "yes").lower() == "yes", "order": order,
                   "commands": _split(meta["commands"], ";"), "source": source,
                   "sections": {s: "\n".join(sections[s]).strip() for s in SECTIONS}, "text": text})
    return lesson


def lessons_dirs(root: Path, cfg: dict[str, Any]) -> list[Path]:
    from lib.config import resolve_overlay_root
    env = os.environ.get("TWOMOD1_GUIDANCE_LESSONS", "").strip()
    core = Path(env) if env else root / "guidance" / "lessons"
    return [core, resolve_overlay_root(root, cfg) / "guidance" / "lessons"]


def load_curriculum(root: Path, cfg: dict[str, Any]) -> list[dict[str, Any]]:
    """Every lesson, overlay overriding core by id, in file order; refuses cycles and unknown prerequisites."""
    by_id: dict[str, dict[str, Any]] = {}
    for folder in lessons_dirs(root, cfg):
        if not folder.is_dir():
            continue
        seen: set[str] = set()
        for path in sorted(folder.glob("*.md")):
            lesson = parse_lesson(path.read_text(encoding="utf-8"), str(path))
            if path.stem != lesson["id"]:
                raise CurriculumError(f"{path}: file name must be <id>.md")
            if lesson["id"] in seen:
                raise CurriculumError(f"{path}: duplicate id {lesson['id']}")
            seen.add(lesson["id"])
            by_id[lesson["id"]] = lesson
    for lesson in by_id.values():
        for req in lesson["requires"]:
            if req not in by_id:
                raise CurriculumError(f"{lesson['source']}: requires unknown lesson {req!r}")
    _refuse_cycles(by_id)
    return sorted(by_id.values(), key=lambda x: (x["order"], x["id"]))


def _refuse_cycles(by_id: dict[str, dict[str, Any]]) -> None:
    mark: dict[str, int] = {}

    def visit(lid: str, path: list[str]) -> None:
        if mark.get(lid) == 2:
            return
        if mark.get(lid) == 1:
            raise CurriculumError("prerequisite cycle: " + " -> ".join(path + [lid]))
        mark[lid] = 1
        for req in by_id[lid]["requires"]:
            visit(req, path + [lid])
        mark[lid] = 2

    for lid in by_id:
        visit(lid, [])


def find(lessons: list[dict[str, Any]], lid: str) -> dict[str, Any] | None:
    return next((x for x in lessons if x["id"] == lid), None)


# ---- progress --------------------------------------------------------------------------------------------

def migrate_profile(profile: Any, lessons: list[dict[str, Any]]) -> dict[str, Any]:
    """Bring any older profile to schema 1: string states become records, missing keys get defaults,
    a lesson that `replaces` an old id inherits its state, and dropped lessons are kept and ignored."""
    base = new_profile()
    prof = profile if isinstance(profile, dict) else {}
    out = dict(base)
    for key in ("help", "signals", "name"):
        val = prof.get(key)
        out[key] = {**base[key], **val} if isinstance(val, dict) else base[key]
    out["muted"] = [m for m in prof.get("muted", []) if isinstance(m, str)]
    states: dict[str, dict[str, Any]] = {}
    raw = prof.get("lessons") if isinstance(prof.get("lessons"), dict) else {}
    for lid, val in raw.items():
        rec = {"state": val} if isinstance(val, str) else (dict(val) if isinstance(val, dict) else {})
        if rec.get("state") in STATES:
            states[str(lid)] = rec
    for lesson in lessons:
        if lesson["id"] in states:
            continue
        for old in lesson["replaces"]:
            if old in states:
                states[lesson["id"]] = {"state": states[old]["state"], "from": old}
                break
    out["lessons"] = states
    out["schema"] = 1
    return out


def state_of(profile: dict[str, Any], lid: str) -> str:
    rec = (profile.get("lessons") or {}).get(lid)
    return rec.get("state", "new") if isinstance(rec, dict) else "new"


def next_lesson(lessons: list[dict[str, Any]], profile: dict[str, Any]) -> dict[str, Any] | None:
    for lesson in lessons:
        if state_of(profile, lesson["id"]) in ("new", "offered") and all(
                state_of(profile, r) in SATISFIED for r in lesson["requires"]):
            return lesson
    return None


def unmet_chain(lessons: list[dict[str, Any]], profile: dict[str, Any], lesson: dict[str, Any]) -> list[dict]:
    """Unmet prerequisites, deepest first, then the lesson itself."""
    out: list[dict[str, Any]] = []

    def walk(item: dict[str, Any]) -> None:
        for req in item["requires"]:
            dep = find(lessons, req)
            if dep is not None and state_of(profile, req) not in SATISFIED and dep not in out:
                walk(dep)
                out.append(dep)

    walk(lesson)
    return out + [lesson]


def pull_forward(lessons: list[dict[str, Any]], profile: dict[str, Any], text: str) -> list[dict[str, Any]]:
    """The first open lesson whose topic words the prompt names, with its unmet prerequisites first."""
    body = strip_quoted(text or "")
    for lesson in lessons:
        if state_of(profile, lesson["id"]) in ("new", "offered", "started") and words_match(lesson["topics"], body):
            return unmet_chain(lessons, profile, lesson)
    return []


def should_ask_name(profile: dict[str, Any]) -> bool:
    return (profile.get("name") or {}).get("consent", "unasked") == "unasked"


def help_level(cfg: dict[str, Any], profile: dict[str, Any] | None, accepted: bool | None = None) -> str:
    """The setting outranks all; then the user's words; then the estimate, unless `auto` is off (D20)."""
    from lib.guidance import HELP_AUTO_ACCEPTED
    from lib.guidance import table
    fixed = str(table(cfg).get("help", "auto"))
    if fixed in SECTIONS:
        return fixed
    help_ = (profile or {}).get("help") or {}
    if not (HELP_AUTO_ACCEPTED if accepted is None else accepted) and help_.get("source") != "user":
        return "more"
    level = help_.get("level", "more")
    return level if level in SECTIONS else "more"


def fill_values(cfg: dict[str, Any], profile: dict[str, Any] | None) -> dict[str, str]:
    agents = cfg.get("agents", {})
    vals = {k: str(agents.get(k, "")) for k in ("exec_a_name", "exec_b_name", "exec_a_short_name",
                                                 "exec_b_short_name")}
    name = ((profile or {}).get("name") or {})
    vals["user_name"] = (name.get("value") or "") if name.get("consent") == "yes" else ""
    return vals


def render_lesson(lesson: dict[str, Any], level: str, fill: dict[str, str]) -> str:
    text = lesson["sections"].get(level) or lesson["sections"]["more"]
    return PLACEHOLDER_RE.sub(lambda m: fill.get(m.group(1), m.group(0)), text)


# ---- model and effort (spec §13) -------------------------------------------------------------------------

def model_advice_path(root: Path) -> Path:
    env = os.environ.get("TWOMOD1_MODEL_ADVICE", "").strip()
    return Path(env) if env else root / "guidance" / "model_advice.json"


def load_model_advice(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as exc:
        raise CurriculumError(f"{path}: cannot read: {exc}") from exc
    acts = data.get("activities") if isinstance(data, dict) else None
    if not isinstance(acts, dict) or not acts:
        raise CurriculumError(f"{path}: needs a non-empty `activities` object")
    for act, per in acts.items():
        for harness in ("claude", "agy"):
            picks = per.get(harness) if isinstance(per, dict) else None
            if not isinstance(picks, list) or not picks or not all(
                    isinstance(p, dict) and isinstance(p.get("model"), str) and isinstance(p.get("effort"), str)
                    for p in picks):
                raise CurriculumError(f"{path}: {act}.{harness} needs a list of {{model, effort}}")
    return data


def advise(advice: dict[str, Any], activity: str, harness: str) -> str:
    picks = advice["activities"][activity][harness]
    first = picks[0]
    rest = "; ".join(f"{p['model']} · {p['effort']}" for p in picks[1:])
    head = f"For {activity}: {first['model']} · {first['effort']}" + (f" (fallback: {rest})" if rest else "")
    if harness == "claude":
        how = f"Switch in session: /model {first['model']} then /effort {first['effort']}."
    else:
        how = (f"The model is chosen at launch: agy --model {first['model']}; "
               f"effort in session: /effort {first['effort']}.")
    return head + ". " + how
