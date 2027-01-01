#!/usr/bin/env python3
# DTG: 202612191030 | STATUS: CURRENT
"""Two-way lint of the guided-mode catalogue (#2mod1_guided_mode spec §11, §14; S4) and of the lessons
(lint_lessons: spec §9, §14, R2, R11; S4.1).

One direction: every name an entry uses exists (setting key, pack, skill, script, refusal kind, anchor, path),
every rendered hint fits its byte limit, and every excerpt is the manual's own words under its anchor.
The other direction (coverage=True): every pack, every `[hard_stops]` key, every refusal kind the hook code can
emit and every script that offers a follow-up has an entry, or sits in guidance/exempt.json with a reason.

The refusal census reads the hard-stop sources listed in REFUSAL_SOURCES; a deny reason written in another
file is not seen (its kind then falls to the catalogue's `general` entry at run time).
Findings are strings "<CODE> <entry id or item>: <detail>"; an empty list means clean.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

from lib import guidance

KINDS = ("topic", "skill", "command", "script", "refusal", "excerpt")
HINT_LIMIT = 400
EXCERPT_LIMIT = 600
PSEUDO_REFUSALS = ("general", "overlay")
REFUSAL_SOURCES = ("scripts/check-hard-stops.py", "scripts/check-dtg-stamps.py", "scripts/lib/hook_gates.py",
                   "scripts/lib/consent.py", "scripts/lib/zsh_traps.py")
# A kind opens a deny reason: a string literal that starts "KIND: ".
KIND_LITERAL_RE = re.compile(r"""(?<![A-Za-z0-9_])f?["']([A-Z][A-Z0-9]*(?:_[A-Z0-9]+)+): """)
# Words 2mod1 already uses for itself, beyond the glossary, skills and scripts (spec §11 names both).
EXTRA_VOCABULARY = {"tripwire", "preflight"}
EXEMPT_SECTIONS = ("packs", "hard_stops", "refusal", "scripts", "volume_i")
SCRIPT_REF_RE = re.compile(r"(?:^|[\s/`])([a-z0-9][a-z0-9_-]*\.py)\b")
PACK_REF_RE = re.compile(r"pack install ([A-Za-z0-9_.-]+)")
SETTING_REF_RE = re.compile(r"`\[([a-z_]+)\] ([a-z_][a-z0-9_]*)")
CODE_SPAN_RE = re.compile(r"`([^`]+)`")
HEADING_RE = re.compile(r"^(#{1,6})\s+(.*?)\s*#*\s*$")


# ---- what 2mod1 has ---------------------------------------------------------------------------------------

def _config(root: Path) -> dict[str, Any]:
    from lib.config import loads_toml
    return loads_toml((root / "2mod1.toml").read_text(encoding="utf-8"))


def packs(root: Path) -> dict[str, Path]:
    folder = root / "packs"
    return {p.name: p for p in sorted(folder.iterdir()) if p.is_dir() and (p / "README.md").is_file()} \
        if folder.is_dir() else {}


def pack_skills(root: Path) -> dict[str, str]:
    """Skill name -> pack name."""
    out = {}
    for name, p in packs(root).items():
        if (p / "skills").is_dir():
            for s in (p / "skills").iterdir():
                if (s / "SKILL.md").is_file():
                    out[s.name] = name
    return out


def core_skills(root: Path) -> set[str]:
    return {s.name for s in (root / "skills").iterdir() if (s / "SKILL.md").is_file()} \
        if (root / "skills").is_dir() else set()


def script_files(root: Path) -> set[str]:
    names = {p.name for p in (root / "scripts").glob("*.py")}
    for p in packs(root).values():
        names |= {s.name for s in (p / "scripts").glob("*.py")} if (p / "scripts").is_dir() else set()
    return names


def offering_scripts(root: Path) -> set[str]:
    """Scripts that call offer_after_script("<name>")."""
    found = set()
    for p in (root / "scripts").glob("*.py"):
        for m in re.finditer(r'offer_after_script\(\s*["\']([a-z0-9-]+)["\']', p.read_text(encoding="utf-8")):
            found.add(m.group(1))
    return found


def refusal_kinds(root: Path) -> set[str]:
    kinds = set()
    for rel in REFUSAL_SOURCES:
        p = root / rel
        if p.is_file():
            kinds |= set(KIND_LITERAL_RE.findall(p.read_text(encoding="utf-8")))
    return kinds


def vocabulary(root: Path) -> set[str]:
    words = set(EXTRA_VOCABULARY)
    gloss = root / "docs" / "reference" / "01_glossary.md"
    if gloss.is_file():
        for term in re.findall(r"^- \*\*([^*]+)\*\*", gloss.read_text(encoding="utf-8"), re.M):
            words |= {w for w in re.findall(r"[a-z0-9]+", term.lower()) if len(w) >= 3}
    for name in core_skills(root) | {Path(s).stem for s in (root / "scripts").glob("*.py")}:
        words.add(name.lower())
        words |= {w for w in name.lower().split("-") if len(w) >= 3}
    return words


def setting_exists(cfg: dict[str, Any], dotted: str) -> bool:
    cur: Any = cfg
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return False
        cur = cur[part]
    return True


# ---- anchors ----------------------------------------------------------------------------------------------

def slug(heading: str) -> str:
    """GitHub's heading anchor: lowercase, punctuation dropped, each space a hyphen."""
    text = re.sub(r"[`*]", "", heading.strip().lower())
    text = re.sub(r"[^\w\- ]", "", text)
    return text.replace(" ", "-")


def anchor_section(root: Path, anchor: str) -> str | None:
    """The text an anchor names: the whole file, or the heading's section up to the next heading of its level."""
    path, _, frag = anchor.partition("#")
    f = root / path
    if not path or not f.is_file() or root.resolve() not in f.resolve().parents:
        return None
    lines = f.read_text(encoding="utf-8").splitlines()
    if not frag:
        return "\n".join(lines)
    start = level = None
    for i, line in enumerate(lines):
        m = HEADING_RE.match(line)
        if not m:
            continue
        if start is None and slug(m.group(2)) == frag:
            start, level = i, len(m.group(1))
        elif start is not None and len(m.group(1)) <= level:
            return "\n".join(lines[start:i])
    return "\n".join(lines[start:]) if start is not None else None


def _norm(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


# ---- the lint ---------------------------------------------------------------------------------------------

def _check_text(e: dict[str, Any], hid: str, root: Path, cfg: dict[str, Any], scripts: set[str],
                pack_names: set[str]) -> list[str]:
    out = []
    text = str(e.get("text", ""))
    for span in CODE_SPAN_RE.findall(text):
        for m in SCRIPT_REF_RE.finditer(" " + span):
            if m.group(1) not in scripts:
                out.append(f"UNKNOWN_SCRIPT {hid}: text names {m.group(1)}")
        for m in PACK_REF_RE.finditer(span):
            if m.group(1) not in pack_names:
                out.append(f"UNKNOWN_PACK {hid}: text installs {m.group(1)}")
    for section, key in SETTING_REF_RE.findall(text):
        if not setting_exists(cfg, f"{section}.{key}"):
            out.append(f"UNKNOWN_KEY {hid}: text names [{section}] {key}")
    return out


def _check_entry(e: dict[str, Any], root: Path, cfg: dict[str, Any], ctx: dict[str, Any]) -> list[str]:
    out: list[str] = []
    hid = str(e.get("id", "?"))
    kind = e.get("kind")
    match = e.get("match") if isinstance(e.get("match"), dict) else {}
    if kind not in KINDS:
        return [f"BAD_KIND {hid}: {kind!r}"]
    if not guidance.ID_RE.match(hid) or hid.split(".", 1)[0] != kind:
        out.append(f"BAD_ID {hid}: an id is <kind>.<slug> in lowercase")
    if not str(e.get("text", "")).strip():
        out.append(f"NO_TEXT {hid}: empty text")
    skills_all = ctx["core_skills"] | set(ctx["pack_skills"])

    if kind == "topic":
        words = [w for w in (match.get("words") or []) if isinstance(w, str) and w.strip()]
        if not words:
            out.append(f"NO_MATCH {hid}: a topic needs match.words")
        for w in words:
            if " " not in w.strip() and w.strip().lower() in ctx["vocabulary"]:
                out.append(f"TOPIC_COLLISION {hid}: {w!r} is a 2mod1 word")
            if w.strip().lower() == "calendar":
                out.append(f"TOPIC_COLLISION {hid}: 'calendar' alone is not a topic word (spec §11)")
    elif kind in ("skill", "command"):
        name = match.get(kind)
        if not name:
            out.append(f"NO_MATCH {hid}: needs match.{kind}")
        elif name not in skills_all:
            out.append(f"UNKNOWN_SKILL {hid}: {name}")
    elif kind == "script":
        name = match.get("script")
        if not name:
            out.append(f"NO_MATCH {hid}: needs match.script")
        elif f"{name}.py" not in ctx["scripts"]:
            out.append(f"UNKNOWN_SCRIPT {hid}: {name}")
    elif kind == "refusal":
        name = match.get("refusal")
        if name not in ctx["refusals"] and name not in PSEUDO_REFUSALS:
            out.append(f"UNKNOWN_REFUSAL {hid}: {name}")
        if not e.get("anchor"):
            out.append(f"NO_ANCHOR {hid}: a refusal names its manual section")
    elif kind == "excerpt":
        named = [(k, match.get(k)) for k in ("skill", "command", "script") if match.get(k)]
        if not named:
            out.append(f"NO_MATCH {hid}: an excerpt follows a skill, command or script")
        for k, name in named:
            if (k == "script" and f"{name}.py" not in ctx["scripts"]) or (k != "script" and name not in skills_all):
                out.append(f"UNKNOWN_SKILL {hid}: {name}")
        if not e.get("anchor"):
            out.append(f"NO_ANCHOR {hid}: an excerpt is drawn by anchor")

    key = e.get("key")
    if key is not None and (not isinstance(key, str) or not setting_exists(cfg, key)):
        out.append(f"UNKNOWN_KEY {hid}: {key}")
    anchor = e.get("anchor")
    section = None
    if anchor:
        section = anchor_section(root, str(anchor))
        if section is None:
            out.append(f"BAD_ANCHOR {hid}: {anchor}")
    if kind == "excerpt" and section is not None and _norm(str(e.get("text", ""))) not in _norm(section):
        out.append(f"EXCERPT_NOT_IN_SOURCE {hid}: the text is not the manual's words under {anchor}")

    cond = e.get("in_place")
    if cond is not None:
        rel = cond.get("path_exists") if isinstance(cond, dict) else None
        setting = cond.get("setting") if isinstance(cond, dict) else None
        if rel:
            parts = str(rel).split("/")
            ok = (len(parts) == 3 and parts[0] == "overlay"
                  and ((parts[1] == "skills" and parts[2] in ctx["pack_skills"])
                       or (parts[1] == "scripts" and parts[2] in ctx["scripts"])))
            if not ok:
                out.append(f"BAD_IN_PLACE {hid}: {rel} is no pack skill or script")
        if setting and not setting_exists(cfg, setting):
            out.append(f"BAD_IN_PLACE {hid}: no setting {setting}")
        if not rel and not setting:
            out.append(f"BAD_IN_PLACE {hid}: needs path_exists or setting")

    out += _check_text(e, hid, root, cfg, ctx["scripts"], set(ctx["packs"]))
    if e.get("harness", "both") not in ("both", "claude", "agy"):
        out.append(f"BAD_HARNESS {hid}: {e.get('harness')!r}")

    if guidance.ID_RE.match(hid):
        fill = match.get("refusal") if kind == "refusal" else "KIND"
        size = len(guidance.render(e, kind=str(fill), script="overlay-hook.py").encode("utf-8"))
        limit = EXCERPT_LIMIT if kind == "excerpt" else HINT_LIMIT
        if size > limit:
            out.append(f"TOO_LONG {hid}: {size} B rendered, limit {limit} B")
    return out


def _covered(catalogue: list[dict[str, Any]], ctx: dict[str, Any], root: Path) -> dict[str, set[str]]:
    keys, refusals, scripts, pack_hits = set(), set(), set(), set()
    for e in catalogue:
        if not isinstance(e, dict):
            continue
        match = e.get("match") if isinstance(e.get("match"), dict) else {}
        if isinstance(e.get("key"), str):
            keys.add(e["key"])
        if e.get("kind") == "refusal":
            refusals.add(match.get("refusal"))
        if e.get("kind") == "script":
            scripts.add(match.get("script"))
        if e.get("kind") == "topic":
            text = str(e.get("text", ""))
            rel = str((e.get("in_place") or {}).get("path_exists", ""))
            for name in ctx["packs"]:
                if f"pack install {name}" in text or rel.split("/")[-1] in ctx["pack_skills"] \
                        and ctx["pack_skills"][rel.split("/")[-1]] == name:
                    pack_hits.add(name)
    return {"keys": keys, "refusals": refusals, "scripts": scripts, "packs": pack_hits}


def lint(root: Path, catalogue: Any, exempt: Any, coverage: bool = True) -> list[str]:
    root = Path(root)
    cfg = _config(root)
    ctx = {"packs": packs(root), "pack_skills": pack_skills(root), "core_skills": core_skills(root),
           "scripts": script_files(root), "refusals": refusal_kinds(root), "vocabulary": vocabulary(root)}
    out: list[str] = []
    if not isinstance(catalogue, list):
        return ["BAD_CATALOGUE catalogue: not a JSON list"]
    seen: set[str] = set()
    for e in catalogue:
        if not isinstance(e, dict) or not isinstance(e.get("id"), str):
            out.append(f"BAD_ENTRY ?: {str(e)[:60]}")
            continue
        if e["id"] in seen:
            out.append(f"DUPLICATE_ID {e['id']}: listed twice")
        seen.add(e["id"])
        out += _check_entry(e, root, cfg, ctx)

    exempt = exempt if isinstance(exempt, dict) else {}
    live = {"packs": set(ctx["packs"]), "hard_stops": set((cfg.get("hard_stops") or {}).keys()),
            "refusal": ctx["refusals"], "scripts": offering_scripts(root), "volume_i": set(volume_i_sections(root))}
    for section, items in exempt.items():
        if section not in EXEMPT_SECTIONS or not isinstance(items, dict):
            out.append(f"BAD_EXEMPTION {section}: unknown section")
            continue
        for item, reason in items.items():
            if not isinstance(reason, str) or not reason.strip():
                out.append(f"BAD_EXEMPTION {item}: an exemption needs a reason")
            if item not in live[section]:
                out.append(f"STALE_EXEMPTION {item}: no such {section} item")

    if coverage:
        got = _covered(catalogue, ctx, root)
        ex = {s: set((exempt.get(s) or {}).keys()) for s in EXEMPT_SECTIONS}
        for name in sorted(live["packs"] - got["packs"] - ex["packs"]):
            out.append(f"UNCOVERED_PACK {name}: no topic entry installs it")
        for key in sorted(live["hard_stops"]):
            if f"hard_stops.{key}" not in got["keys"] and key not in ex["hard_stops"]:
                out.append(f"UNCOVERED_KEY hard_stops.{key}: no entry names it")
        for kind in sorted(live["refusal"] - got["refusals"] - ex["refusal"]):
            out.append(f"UNCOVERED_REFUSAL {kind}: no refusal entry")
        for name in PSEUDO_REFUSALS:
            if name not in got["refusals"]:
                out.append(f"UNCOVERED_REFUSAL {name}: no refusal entry")
        for name in sorted(live["scripts"] - got["scripts"] - ex["scripts"]):
            out.append(f"UNCOVERED_SCRIPT {name}: offers a follow-up but has no script entry")
    return out


# ---- the lesson lint (S4.1; spec §9, §14, R2, R11) -------------------------------------------------------

SECTION_LIMITS = {"more": 3000, "some": 1600, "less": 800}
FIRST_LESSON = "first-session"
# Slash commands the harnesses build in, which a lesson may name beside 2mod1's own skills (S0 command lists).
BUILTIN_SLASH = {"model", "effort", "context", "usage"}
# A code span that starts like one of these is a command, and must match one of the lesson's templates (R2).
COMMAND_STARTS = ("python3 ", "git ", "claude ", "agy ", "curl ", "mkdir ", "cp ", "sudo ")
SLASH_RE = re.compile(r"^/([a-z][a-z0-9-]*)(?:\s|$)")
FLAG_RE = re.compile(r"(?<![\w-])(--[a-z][a-z0-9-]*)")
PLACEHOLDER_RE = re.compile(r"\{([a-z_]+)\}")
# The longest name the profile stores (spec §9), used when measuring a rendered section.
LONGEST_NAME = "x" * 40


def volume_i_sections(root: Path) -> list[str]:
    """Every `##` section of Volume I's chapters, as `docs/operations/<file>#<slug>`."""
    out = []
    for f in sorted((Path(root) / "docs" / "operations").glob("0*.md")):
        for line in f.read_text(encoding="utf-8").splitlines():
            m = HEADING_RE.match(line)
            if m and len(m.group(1)) == 2:
                out.append(f"docs/operations/{f.name}#{slug(m.group(2))}")
    return out


def _parent_section(root: Path, anchor: str) -> str | None:
    """The Volume I `##` section an anchor sits in (itself, or the `##` above its `###`)."""
    path, _, frag = anchor.partition("#")
    f = Path(root) / path
    if not frag or not path.startswith("docs/operations/") or not f.is_file():
        return None
    parent = None
    for line in f.read_text(encoding="utf-8").splitlines():
        m = HEADING_RE.match(line)
        if not m:
            continue
        if len(m.group(1)) == 2:
            parent = slug(m.group(2))
        if slug(m.group(2)) == frag:
            return f"{path}#{parent}" if parent and len(m.group(1)) >= 2 else None
    return None


def _template_re(template: str) -> re.Pattern[str]:
    parts = re.split(r"(\{[a-z_]+\})", template.strip())
    return re.compile("".join(r"[^\s`]+" if PLACEHOLDER_RE.fullmatch(p) else re.escape(p) for p in parts))


def _script_path(root: Path, rel: str, ctx: dict[str, Any]) -> Path | None:
    """A command's script: scripts/<x>.py in the core, or overlay/scripts/<x>.py from a pack."""
    if rel.startswith("scripts/") and (Path(root) / rel).is_file():
        return Path(root) / rel
    if rel.startswith("overlay/scripts/"):
        name = rel.split("/")[-1]
        for p in ctx["packs"].values():
            if (p / "scripts" / name).is_file():
                return p / "scripts" / name
    return None


def _check_command(cmd: str, lid: str, root: Path, ctx: dict[str, Any], what: str) -> list[str]:
    out = []
    cmd = cmd.strip()
    m = SLASH_RE.match(cmd)
    if m:
        if m.group(1) not in ctx["core_skills"] | set(ctx["pack_skills"]) | BUILTIN_SLASH:
            out.append(f"UNKNOWN_SKILL {lid}: {what} names /{m.group(1)}")
        return out
    toks = cmd.split()
    if len(toks) >= 2 and toks[0] == "python3" and toks[1].endswith(".py"):
        path = _script_path(root, toks[1], ctx)
        if path is None:
            out.append(f"UNKNOWN_SCRIPT {lid}: {what} runs {toks[1]}")
            return out
        source = path.read_text(encoding="utf-8")
        for flag in FLAG_RE.findall(" ".join(toks[2:])):
            if f'"{flag}"' not in source and f"'{flag}'" not in source:
                out.append(f"UNKNOWN_FLAG {lid}: {toks[1]} has no {flag}")
    return out


def _lint_lesson(x: dict[str, Any], root: Path, cfg: dict[str, Any], ctx: dict[str, Any]) -> list[str]:
    from lib import curriculum
    lid = x["id"]
    out: list[str] = []
    for a in x["anchors"]:
        if anchor_section(root, a) is None:
            out.append(f"BAD_ANCHOR {lid}: {a}")
    for c in x["commands"]:
        out += _check_command(c, lid, root, ctx, "a command")
    check = x.get("check")
    if check:
        toks = check.split()
        if re.search(r"[;&|<>`$]", check) or len(toks) < 2 or toks[0] != "python3" \
                or _script_path(root, toks[1], ctx) is None:
            out.append(f"BAD_CHECK {lid}: a check is one python3 command of a known script, no shell: {check}")
        else:
            out += _check_command(check, lid, root, ctx, "the check")
    elif "lesson mark" not in x["done_when"]:
        out.append(f"NO_CHECK {lid}: no check, and done_when does not say the user marks it (lesson mark)")
    templates = [_template_re(c) for c in x["commands"]]
    fill_keys = set(curriculum.fill_values({}, None))
    fill = {k: "Scipio-Solon" for k in fill_keys}
    fill["user_name"] = LONGEST_NAME
    for sec in curriculum.SECTIONS:
        text = x["sections"][sec]
        # A template's own {placeholders} are the model's to fill (R2); any other must be a profile or config value.
        prose = CODE_SPAN_RE.sub(lambda m: "" if any(t.fullmatch(m.group(1).strip()) for t in templates)
                                 else m.group(0), text)
        for ph in sorted(set(PLACEHOLDER_RE.findall(prose)) - fill_keys):
            out.append(f"UNKNOWN_PLACEHOLDER {lid}: {{{ph}}} in {sec}")
        for span in CODE_SPAN_RE.findall(text):
            for m in SCRIPT_REF_RE.finditer(" " + span):
                if m.group(1) not in ctx["scripts"]:
                    out.append(f"UNKNOWN_SCRIPT {lid}: {sec} names {m.group(1)}")
            if SLASH_RE.match(span):
                out += _check_command(span, lid, root, ctx, sec)
            elif span.startswith(COMMAND_STARTS) and not any(t.fullmatch(span.strip()) for t in templates):
                out.append(f"CMD_NOT_TEMPLATE {lid}: {sec} shows `{span}`, which matches no command template")
        for section, key in SETTING_REF_RE.findall(text):
            if not setting_exists(cfg, f"{section}.{key}"):
                out.append(f"UNKNOWN_KEY {lid}: {sec} names [{section}] {key}")
        size = len(curriculum.render_lesson(x, sec, fill).encode("utf-8"))
        if size > SECTION_LIMITS[sec]:
            out.append(f"TOO_LONG {lid}: {sec} is {size} B rendered, limit {SECTION_LIMITS[sec]} B")
    return out


def lint_lessons(root: Path, folder: Path, exempt: Any, coverage: bool = True) -> list[str]:
    """Findings for every lesson in `folder` (a core or overlay lessons folder); an empty list means clean."""
    from lib import curriculum
    root, folder = Path(root), Path(folder)
    cfg = _config(root)
    ctx = {"packs": packs(root), "pack_skills": pack_skills(root), "core_skills": core_skills(root),
           "scripts": script_files(root)}
    out: list[str] = []
    lessons: dict[str, dict[str, Any]] = {}
    for path in sorted(folder.glob("*.md")) if folder.is_dir() else []:
        try:
            x = curriculum.parse_lesson(path.read_text(encoding="utf-8"), path.name)
        except curriculum.CurriculumError as exc:
            out.append(f"LESSON_PARSE {path.stem}: {exc}")
            continue
        if path.stem != x["id"]:
            out.append(f"LESSON_PARSE {path.stem}: file name must be <id>.md")
        lessons[x["id"]] = x
    for x in lessons.values():
        out += _lint_lesson(x, root, cfg, ctx)
        for req in x["requires"]:
            if req not in lessons:
                out.append(f"LESSON_PARSE {x['id']}: requires unknown lesson {req!r}")
    if FIRST_LESSON not in lessons:
        out.append(f"NO_FIRST_LESSON {FIRST_LESSON}: the curriculum starts there")
    else:
        if lessons[FIRST_LESSON]["requires"]:
            out.append(f"NOT_REACHABLE {FIRST_LESSON}: the first lesson requires nothing")
        reach: dict[str, bool] = {FIRST_LESSON: True}

        def reaches(lid: str, seen: frozenset[str]) -> bool:
            if lid in reach:
                return reach[lid]
            if lid in seen or lid not in lessons:
                return False
            reach[lid] = bool(lessons[lid]["requires"]) and all(
                reaches(r, seen | {lid}) for r in lessons[lid]["requires"])
            return reach[lid]

        for lid in sorted(lessons):
            if not reaches(lid, frozenset()):
                out.append(f"NOT_REACHABLE {lid}: its prerequisites do not lead back to {FIRST_LESSON}")

    exempt = exempt if isinstance(exempt, dict) else {}
    vol = volume_i_sections(root)
    ex = exempt.get("volume_i") or {}
    for item, reason in (ex.items() if isinstance(ex, dict) else []):
        if not isinstance(reason, str) or not reason.strip():
            out.append(f"BAD_EXEMPTION {item}: an exemption needs a reason")
        if item not in vol:
            out.append(f"STALE_EXEMPTION {item}: no such Volume I section")
    if coverage:
        taught = set()
        for x in lessons.values():
            for a in x["anchors"]:
                parent = _parent_section(root, a)
                if parent:
                    taught.add(parent)
        for a in vol:
            if a not in taught and a not in ex:
                out.append(f"UNCOVERED_SECTION {a}: no lesson anchors it")
    return out
