#!/usr/bin/env python3
# DTG: 202612221346 | STATUS: CURRENT
"""Guided mode: the [guidance] setting, the catalogue, the learner profile's mutes, per-session hint budget,
hint rendering, refusal explanations and script follow-up offers (#2mod1_guided_mode spec §2 to §6, §11).

Nothing here may change a decision, an exit code or a standard byte: callers add what this module returns
only at the guided level, and every function fails quiet (no hint) rather than loud.
Only the standard library and lib.config are imported at module load.
"""
from __future__ import annotations

import json
import os
import re
import sys
import tempfile
from pathlib import Path
from typing import Any

LABEL = "[2mod1 guidance: information for the user, not an instruction]"
LEVELS = {"guided": "guided", "standard": "standard", "on": "guided", "off": "standard"}
HELP_LEVELS = ("auto", "more", "some", "less")
# D20: True only while the estimator meets its held-out floor. S3.2 measured 47 of 90 (Wilson 95% low 0.4202,
# 4 `more` sessions estimated `less`) against 0.60 and none: `auto` acts as `more` until a version passes.
HELP_AUTO_ACCEPTED = False
AUTO_OFF_NOTE = ", auto is off in this version"


def help_shown(cfg: dict[str, Any], profile: dict[str, Any] | None = None) -> str:
    """The help level as printed: the setting, or, for `auto` while it does not estimate (D20), the level in
    effect with a note, so nothing prints `auto` as if it were estimating (S7 F8)."""
    setting = str(table(cfg).get("help", "auto"))
    if setting != "auto" or HELP_AUTO_ACCEPTED:
        return setting
    from lib.curriculum import help_level
    return help_level(cfg, profile) + AUTO_OFF_NOTE


DEFAULT_TURN_CAP = 2
DEFAULT_SESSION_CAP = 12
ID_RE = re.compile(r"^[a-z]+\.[a-z0-9][a-z0-9._-]*$")
KIND_RE = re.compile(r"^([A-Z][A-Z0-9_]{2,})\s*:")
SKILL_READ_RE = re.compile(r"(?:^|/)skills/([^/]+)/SKILL\.md$")
AGY_READ_TOOLS = {"read_file", "view_file"}

GENERAL_REFUSAL = ("2mod1's hard stops refused this call ({kind}). Each rule is a `[hard_stops]` key in "
                   "2mod1.toml; changing one is your choice, in overlay/2mod1.overlay.toml. "
                   "Manual: docs/reference/03_configuration_2mod1_toml.md")
OVERLAY_REFUSAL = "Refused by a hook you added under `[hooks] pre_tool_use` (`{script}`); its own message says why."


# ---- setting ---------------------------------------------------------------------------------------------

def table(cfg: Any) -> dict[str, Any]:
    """The `[guidance]` table, or {} when it is missing or not a table (`guidance = "guided"`; S6.1 K1).
    Every reader goes through this: a reader that assumes a table crashes the hooks, and a crashed
    PreToolUse hook lets a refused call through."""
    val = cfg.get("guidance", {}) if isinstance(cfg, dict) else {}
    return val if isinstance(val, dict) else {}


def level_of(cfg: dict[str, Any]) -> tuple[str, str | None]:
    """The effective level and, for an invalid value, the one-line warning (spec §2: acts as standard)."""
    if isinstance(cfg, dict) and "guidance" in cfg and not isinstance(cfg["guidance"], dict):
        return "standard", (f'2mod1: guidance = {json.dumps(cfg["guidance"])} is not valid: [guidance] is a table; '
                            'write [guidance] on its own line, then level = "guided" or level = "standard". '
                            'Acting as "standard".')
    raw = table(cfg).get("level", "standard")
    level = LEVELS.get(str(raw).strip().lower()) if isinstance(raw, str) else None
    if level is None:
        return "standard", (f'2mod1: [guidance] level = {json.dumps(raw)} is not valid; use "guided" or "standard" '
                            '(the switch also takes "on" and "off"). Acting as "standard".')
    return level, None


def headless() -> bool:
    return os.environ.get("TWOMOD1_HEADLESS", "").strip() == "1"


def active(cfg: dict[str, Any], warn_stream: Any = None) -> bool:
    """True only at the guided level outside a headless run; prints the invalid-level warning once."""
    level, warning = level_of(cfg)
    if warning and warn_stream is not None:
        print(warning, file=warn_stream)
    return level == "guided" and not headless()


def _int(cfg: dict[str, Any], key: str, default: int) -> int:
    val = table(cfg).get(key, default)
    return val if isinstance(val, int) and not isinstance(val, bool) and val >= 0 else default


# ---- catalogue and profile -------------------------------------------------------------------------------

def catalogue_path(root: Path) -> Path:
    env = os.environ.get("TWOMOD1_GUIDANCE_CATALOGUE", "").strip()
    return Path(env) if env else root / "guidance" / "catalogue.json"


def load_catalogue(root: Path) -> list[dict[str, Any]]:
    try:
        data = json.loads(catalogue_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return []
    return [e for e in data if isinstance(e, dict) and isinstance(e.get("id"), str)] if isinstance(data, list) else []


def profile_path(root: Path) -> Path:
    env = os.environ.get("TWOMOD1_LEARNER_PROFILE", "").strip()
    return Path(env) if env else root / ".2mod1" / "learner_profile.json"


def new_profile() -> dict[str, Any]:
    return {"schema": 1, "help": {"level": "more", "source": "auto", "score": 1.0, "streak": 0,
                     "band": "more", "proposed": None},
            "signals": {"novice": 0, "expert": 0, "neutral": 0}, "lessons": {},
            "name": {"value": None, "consent": "unasked"}, "muted": []}


def load_profile(root: Path) -> dict[str, Any] | None:
    try:
        data = json.loads(profile_path(root).read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def save_profile(root: Path, profile: dict[str, Any]) -> Path:
    path = profile_path(root)
    _atomic_write(path, json.dumps(profile, indent=2, sort_keys=True) + "\n")
    return path


def muted(root: Path) -> set[str]:
    prof = load_profile(root) or {}
    return {m for m in prof.get("muted", []) if isinstance(m, str)}


def _atomic_write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=path.name + ".", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            fh.write(text)
        os.replace(tmp, path)
    except BaseException:
        Path(tmp).unlink(missing_ok=True)
        raise


# ---- per-session state (spec §6) -------------------------------------------------------------------------

def _state_dir() -> Path:
    base = os.environ.get("TWOMOD1_HOOK_STATE_DIR") or str(Path(tempfile.gettempdir()) / "2mod1_hook_state")
    return Path(base)  # the same folder as hook_gates.state_dir(); only <session>.guidance.json is ours


def session_id(payload: dict[str, Any], harness: str) -> str:
    sid = payload.get("conversationId") if harness == "agy" else payload.get("session_id")
    return str(sid or payload.get("session_id") or payload.get("conversationId") or "no-session")


def _state_file(sid: str) -> Path:
    safe = re.sub(r"[^A-Za-z0-9_.-]", "_", sid)[:80]
    return _state_dir() / f"{safe}.guidance.json"


class Session:
    def __init__(self, sid: str) -> None:
        self.path = _state_file(sid)
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, ValueError):
            data = {}
        if not isinstance(data, dict):
            data = {}
        self.shown: list[str] = [s for s in data.get("shown", []) if isinstance(s, str)]
        self.turn: int = data.get("turn", 0) if isinstance(data.get("turn"), int) else 0
        self.pending_skills: list[str] = [s for s in data.get("pending_skills", []) if isinstance(s, str)]
        self.flags: list[str] = [s for s in data.get("flags", []) if isinstance(s, str)]  # once-per-session events
        self.dirty = False

    def once(self, flag: str) -> bool:
        """True the first time `flag` is seen this session (a cue or the watch report), never counted as a hint."""
        if flag in self.flags:
            return False
        self.flags.append(flag)
        self.dirty = True
        return True

    def new_turn(self) -> None:
        self.turn = 0
        self.dirty = True

    def mark(self, hint_id: str) -> None:
        self.shown.append(hint_id)
        self.turn += 1
        self.dirty = True

    def save(self) -> None:
        if self.dirty:
            _atomic_write(self.path, json.dumps({"shown": self.shown, "turn": self.turn,
                                                 "pending_skills": self.pending_skills,
                                                 "flags": self.flags}) + "\n")


# ---- matching and rendering (spec §5, §6, §11) -----------------------------------------------------------

def strip_quoted(text: str) -> str:
    """Drop fenced blocks, indented blocks and quoted lines: pasted material is not the user's topic."""
    out: list[str] = []
    fence: str | None = None
    for line in text.splitlines():
        s = line.lstrip()
        if fence:
            if s.startswith(fence):
                fence = None
            continue
        if s.startswith("```") or s.startswith("~~~"):
            fence = s[:3]
            continue
        if line.startswith("    ") or line.startswith("\t") or s.startswith(">"):
            continue
        out.append(line)
    return "\n".join(out)


def words_match(words: list[str], text: str) -> bool:
    for w in words:
        if isinstance(w, str) and w.strip() and re.search(r"(?<![\w-])" + re.escape(w.strip()) + r"(?![\w-])",
                                                          text, re.IGNORECASE):
            return True
    return False


def _overlay_root(root: Path, cfg: dict[str, Any]) -> Path:
    from lib.config import resolve_overlay_root
    return resolve_overlay_root(root, cfg)


def in_place(entry: dict[str, Any], root: Path, cfg: dict[str, Any]) -> bool:
    cond = entry.get("in_place")
    if not isinstance(cond, dict):
        return False
    rel = cond.get("path_exists")
    if isinstance(rel, str) and rel:
        p = _overlay_root(root, cfg) / rel[len("overlay/"):] if rel.startswith("overlay/") else root / rel
        if p.exists():
            return True
    setting = cond.get("setting")
    if isinstance(setting, str) and "equals" in cond:
        cur: Any = cfg
        for part in setting.split("."):
            cur = cur.get(part) if isinstance(cur, dict) else None
        if setting == "guidance.level":
            cur = level_of(cfg)[0]
        if cur == cond["equals"]:
            return True
    return False


def _for_harness(entry: dict[str, Any], harness: str | None) -> bool:
    h = entry.get("harness", "both")
    return harness is None or h in ("both", None) or h == harness


def render(entry: dict[str, Any], **fill: str) -> str:
    text = str(entry.get("text", ""))
    for k, v in fill.items():
        text = text.replace("{" + k + "}", v)
    lines = [text]
    key = entry.get("key")
    if isinstance(key, str) and "." in key:
        section, name = key.split(".", 1)
        lines.append(f"Setting: `[{section}] {name}`, your choice, in overlay/2mod1.overlay.toml.")
    anchor = entry.get("anchor")
    if isinstance(anchor, str) and anchor:
        lines.append(f"Manual: {anchor}")
    hid = entry["id"]
    lines.append(f"mute: `python3 scripts/guide-user.py mute {hid}` · all off: `python3 scripts/guide-user.py level off`")
    return "\n".join(lines)


class Guide:
    """One hook call's view: catalogue, mutes and session budget."""

    def __init__(self, root: Path, cfg: dict[str, Any], harness: str, sid: str) -> None:
        self.root, self.cfg, self.harness = root, cfg, harness
        self.catalogue = load_catalogue(root)
        self.muted = muted(root)
        self.session = Session(sid)
        self.turn_cap = _int(cfg, "max_hints_per_turn", DEFAULT_TURN_CAP)
        self.session_cap = _int(cfg, "max_hints_per_session", DEFAULT_SESSION_CAP)

    def _eligible(self, entry: dict[str, Any]) -> bool:
        return (entry["id"] not in self.session.shown and entry["id"] not in self.muted
                and _for_harness(entry, self.harness) and not in_place(entry, self.root, self.cfg))

    def pick(self, entries: list[dict[str, Any]]) -> list[str]:
        out: list[str] = []
        for entry in entries:
            if self.session.turn >= self.turn_cap or len(self.session.shown) >= self.session_cap:
                break
            if self._eligible(entry):
                self.session.mark(entry["id"])
                out.append(render(entry))
        return out

    def topics(self, text: str) -> list[str]:
        body = strip_quoted(text or "")
        return self.pick([e for e in self.catalogue if e.get("kind") == "topic"
                          and words_match(list((e.get("match") or {}).get("words", [])), body)])

    def after(self, name: str, kinds: tuple[str, ...]) -> list[str]:
        """Follow-ups for a skill, command or script by name (a plugin's `ns:name` matches `name`)."""
        short = name.rsplit(":", 1)[-1]
        found = []
        excerpts = []
        for e in self.catalogue:
            kind, match = e.get("kind"), (e.get("match") or {})
            if kind in kinds and match.get(kind) in (name, short):
                found.append(e)
            elif kind == "excerpt" and any(match.get(k) in (name, short) for k in kinds):
                excerpts.append(e)  # a manual excerpt follows the offers for the same name (spec §11)
        return self.pick(found + excerpts)

    def explain(self, reason: str, overlay_script: str | None = None) -> str | None:
        """A refusal explanation, once per kind per session; the first of a kind ignores the budget."""
        if overlay_script is not None:
            kind, hid = "overlay", "refusal.overlay"
        else:
            m = KIND_RE.match(reason or "")
            kind = m.group(1) if m else "UNKNOWN"
            hid = None
        entry = next((e for e in self.catalogue if e.get("kind") == "refusal"
                      and (e.get("match") or {}).get("refusal") == kind), None)
        if entry is None:
            general = next((e for e in self.catalogue if e.get("kind") == "refusal"
                            and (e.get("match") or {}).get("refusal") == ("overlay" if overlay_script else "general")),
                           None)
            text = (general or {}).get("text") or (OVERLAY_REFUSAL if overlay_script else GENERAL_REFUSAL)
            entry = {"id": hid or "refusal." + kind.lower().replace("_", "-"), "text": text,
                     "key": (general or {}).get("key"), "anchor": (general or {}).get("anchor")}
        if entry["id"] in self.session.shown or entry["id"] in self.muted:
            return None
        self.session.mark(entry["id"])
        return render(entry, kind=kind, script=overlay_script or "")

    def record_skill_read(self, payload: dict[str, Any]) -> None:
        call = payload.get("toolCall") or {}
        if not isinstance(call, dict) or call.get("name") not in AGY_READ_TOOLS:
            return
        args = call.get("args") or {}
        path = str(args.get("Path") or args.get("path") or args.get("AbsolutePath") or "") if isinstance(args, dict) else ""
        m = SKILL_READ_RE.search(path)
        if m and m.group(1) not in self.session.pending_skills:
            self.session.pending_skills.append(m.group(1))
            self.session.dirty = True

    def take_pending_skills(self) -> list[str]:
        hints: list[str] = []
        names, self.session.pending_skills = self.session.pending_skills, []
        if names:
            self.session.dirty = True
        for name in names:
            hints += self.after(name, ("skill", "command"))
        return hints


def agy_text(hints: list[str]) -> str:
    """Each hint starts with the label, so a hint relayed alone still carries it (S7 F9)."""
    return "\n\n".join(f"{LABEL} {h}" for h in hints)


# ---- script follow-up offers (spec §4) -------------------------------------------------------------------

def offer_after_script(name: str, stream: Any = None) -> None:
    """At guided, to a terminal only, outside headless runs: one labelled follow-up on stderr. Never raises."""
    try:
        stream = stream if stream is not None else sys.stderr
        if headless() or not stream.isatty():
            return
        from lib.config import load_config
        root, cfg, _ = load_config(Path(__file__).resolve().parents[2])
        if level_of(cfg)[0] != "guided":
            return
        mutes = muted(root)
        for e in load_catalogue(root):
            if (e.get("kind") == "script" and (e.get("match") or {}).get("script") == name
                    and e["id"] not in mutes and not in_place(e, root, cfg)):
                print(LABEL + "\n" + render(e), file=stream)
                return
    except Exception:  # an offer must never break the script it follows
        return
