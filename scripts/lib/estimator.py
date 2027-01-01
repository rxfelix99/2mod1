#!/usr/bin/env python3
# DTG: 202612221343 | STATUS: CURRENT
"""Guided mode's help-level estimator (#2mod1_guided_mode spec §10; R12, D10, D11, D20).

A deterministic scorer is the record: each prompt gets a signal sum (novice phrases up; exact 2mod1 names,
pasted errors, flags and TOML tables down), the running score follows the signal prompts, and the estimated
band changes only after HYSTERESIS consecutive signal prompts outside the current band. Policy on top: a rise
is applied with an undo line, a fall is proposed once, the floor holds `some` while a core lesson is open,
the user's words fix the level until `guide-user.py help auto`, and a fixed setting turns all of it off.
No prompt text is ever stored: only the score, the band, counts and the level. Standard library only.
"""
from __future__ import annotations

import os
import re
from pathlib import Path
from typing import Any

from lib.guidance import HELP_AUTO_ACCEPTED, strip_quoted, table

# ---- parameters (tuned on tests/fixtures/guidance_help_tuning.json only) ---------------------------------
START = 1.0
ALPHA = 0.6            # weight of the new prompt in the running score
CLIP = 2               # a prompt's sum is clipped to [-CLIP, +CLIP]
NOVICE_CAP = 2
HOW_DO_I = 1.0         # weight of the "how do I" pattern (the others weigh 1)
PLAIN_QUESTION = 0.5   # weight of a question with no other signal (negative: evidence of some fluency)
EXPERT_WEIGHT = 1.0    # weight of each expert row
UPPER = 0.5            # above: more
LOWER = -0.5           # below: less; between, inclusive: some
HYSTERESIS = 2
BANDS = ("more", "some", "less")
ORDER = {b: i for i, b in enumerate(BANDS)}

NOVICE_PATTERNS = [
    re.compile(r"\bwhat(?:'s|’s| is| are)\b", re.I),
    re.compile(r"\bwhat does\b.*\b(?:mean|do)\b", re.I),
    re.compile(r"\bhow (?:do|can|would|should) i\b", re.I),
    re.compile(r"\b(?:i (?:don't|don’t|do not|didn't|didn’t) (?:understand|get it)|confus(?:ed|ing))\b", re.I),
    re.compile(r"\bexplain\b", re.I),
    re.compile(r"\b(?:i'm|i’m|i am) new\b|\bnew to (?:this|all|agents|the terminal|terminals|coding)\b|\bbeginner\b", re.I),
]
TRACEBACK_RE = re.compile(r"^\s*Traceback \(most recent call last\)", re.M)
ERROR_PATH_RE = re.compile(r"\b\w*Error:.*(?:/|\\)\S+")
FLAG_RE = re.compile(r"(?<![\w-])--[a-z][a-z0-9-]+")
TABLE_RE = re.compile(r"\[([a-z_][a-z0-9_.]*)\]")
TOKEN_RE = re.compile(r"[\w./~-]+")
BACKTICK_RE = re.compile(r"`([^`\n]+)`")
GLOSSARY_RE = re.compile(r"^- \*\*([^*:]+?)(?: \([^)]*\))?:\*\*", re.M)

USER_WORDS = [
    (re.compile(r"\bless help\b|\bbe brief\b|\bbriefer\b", re.I), "less"),
    (re.compile(r"\bmore help\b|\bexplain more\b", re.I), "more"),
]
SKIP_DIRS = {".git", ".2mod1", "__pycache__", "node_modules"}


class Vocab:
    """The exact names an expert uses: settings keys, tables, scripts, skills, repo paths; glossary terms."""

    def __init__(self, keys: set[str], tables: set[str], scripts: set[str], skills: set[str],
                 paths: set[str], basenames: set[str], glossary: set[str]) -> None:
        self.keys, self.tables, self.scripts, self.skills = keys, tables, scripts, skills
        self.paths, self.basenames, self.glossary = paths, basenames, glossary

    @classmethod
    def from_repo(cls, root: Path, cfg: dict[str, Any]) -> "Vocab":
        keys: set[str] = set()
        tables = {t for t, v in cfg.items() if isinstance(v, dict)}
        for t in tables:
            keys.update(k for k in cfg[t] if isinstance(k, str))
        paths: set[str] = set()
        for dirpath, dirnames, filenames in os.walk(root):
            dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS]
            rel = os.path.relpath(dirpath, root)
            for d in dirnames:
                paths.add(os.path.normpath(os.path.join(rel, d)))
            for f in filenames:
                paths.add(os.path.normpath(os.path.join(rel, f)))
        for val in (cfg.get("paths") or {}).values():   # configured paths, some inside skipped folders
            if isinstance(val, str) and val:
                paths.add(os.path.normpath(val))
        scripts = {Path(p).name for p in paths if p.endswith((".py", ".sh")) and "/scripts/" in "/" + p}
        skills = {Path(p).parent.name for p in paths if p.endswith("SKILL.md")}
        basenames = {Path(p).name for p in paths if "." in Path(p).name and not Path(p).name.startswith(".")}
        glossary: set[str] = set()
        gfile = root / "docs" / "reference" / "01_glossary.md"
        try:
            for m in GLOSSARY_RE.finditer(gfile.read_text(encoding="utf-8")):
                for part in re.split(r"\s*/\s*", m.group(1)):
                    part = re.sub(r"\(.*?\)|`", "", part).strip().lower()
                    if len(part) > 3:
                        glossary.add(part)
        except OSError:
            pass
        return cls(keys, tables, scripts, skills, paths, basenames, glossary)

    def names_identifier(self, text: str) -> bool:
        ticked = {t.strip() for t in BACKTICK_RE.findall(text)}
        for tok in TOKEN_RE.findall(text) + list(ticked):
            tok = tok.strip(".,;:!?)('\"").lstrip("/") if not tok.startswith(("./", "~")) else tok
            if not tok:
                continue
            name = tok.rsplit("/", 1)[-1]
            if name in self.scripts or (("-" in name) and (name + ".py") in self.scripts):
                return True
            if name in self.skills and ("-" in name or tok in ticked or f"/{name}" in text):
                return True
            if name in self.keys and ("_" in name or tok in ticked):
                return True
            if "/" in tok and os.path.normpath(tok.lstrip("./")) in self.paths:
                return True
            if "." in name and name in self.basenames and not name.endswith("."):
                return True
        return False

    def asks_glossary(self, text: str) -> bool:
        for sentence in re.split(r"(?<=[?])\s+|\n", text):
            s = sentence.strip().lower()
            if s.endswith("?") and any(re.search(r"\b" + re.escape(g) + r"\b", s) for g in self.glossary):
                if not self.names_identifier(sentence):
                    return True
        return False


def _signals(text: str, vocab: Vocab) -> tuple[float, float]:
    """(novice points, expert points) of one prompt, before clipping."""
    body = strip_quoted(text or "")
    novice = sum((HOW_DO_I if i == 2 else 1.0) for i, p in enumerate(NOVICE_PATTERNS) if p.search(body))
    if vocab.asks_glossary(body):
        novice += 1
    novice = min(novice, NOVICE_CAP)
    expert = 0.0
    if vocab.names_identifier(body):
        expert += 1
    full = text or ""
    if TRACEBACK_RE.search(full) or ERROR_PATH_RE.search(full) or _long_fence(full):
        expert += 1
    tables = [t for t in TABLE_RE.findall(body) if t in vocab.tables or "_" in t]
    if FLAG_RE.search(body) or tables:
        expert += 1
    expert *= EXPERT_WEIGHT
    if not novice and not expert and PLAIN_QUESTION and "?" in body:
        expert = PLAIN_QUESTION
    return novice, expert


def _long_fence(text: str) -> bool:
    inside, count = False, 0
    for line in text.splitlines():
        if line.lstrip().startswith(("```", "~~~")):
            if inside and count >= 4:
                return True
            inside, count = not inside, 0
        elif inside:
            count += 1
    return inside and count >= 4


def prompt_score(text: str, vocab: Vocab) -> float:
    novice, expert = _signals(text, vocab)
    s = max(-CLIP, min(CLIP, novice - expert))
    return int(s) if float(s).is_integer() else s


def has_signal(text: str, vocab: Vocab) -> bool:
    return any(_signals(text, vocab))


def band_of(score: float) -> str:
    return "more" if score > UPPER else ("less" if score < LOWER else "some")


def new_state() -> dict[str, Any]:
    return {"score": START, "streak": 0, "band": "more"}


def step(state: dict[str, Any], s: float, signal: bool | None = None) -> dict[str, Any]:
    """One prompt. A prompt with no signal changes nothing (spec §10)."""
    if not (s != 0 if signal is None else signal):
        return state
    s = max(-CLIP, min(CLIP, s))
    score = (1 - ALPHA) * float(state.get("score", START)) + ALPHA * s
    band = state.get("band", "more")
    raw = band_of(score)
    # Kept as measured in S3.2: any off-band reading counts toward the streak. Requiring the SAME new band
    # (S6 review A6) moved 2 tuning sessions; it waits for the next estimator version and its fresh blind set.
    streak = int(state.get("streak", 0)) + 1 if raw != band else 0
    if streak >= HYSTERESIS:
        band, streak = raw, 0
    state.update({"score": round(score, 6), "streak": streak, "band": band})
    return state


def estimate(turns: list[str], vocab: Vocab) -> str:
    """The estimated band at the end of a session (after hysteresis, before the floor): what S3.2 measures."""
    state = new_state()
    for t in turns:
        step(state, prompt_score(t, vocab), has_signal(t, vocab))
    return state["band"]


# ---- policy (spec §10) -----------------------------------------------------------------------------------

def user_words(text: str) -> str | None:
    body = strip_quoted(text or "")
    for rx, level in USER_WORDS:
        if rx.search(body):
            return level
    return None


def core_open(lessons: list[dict[str, Any]], profile: dict[str, Any]) -> bool:
    from lib.curriculum import SATISFIED, state_of
    return any(x.get("core") and state_of(profile, x["id"]) not in SATISFIED for x in lessons)


GUIDE = "python3 scripts/guide-user.py help"


def observe_prompt(profile: dict[str, Any], text: str, cfg: dict[str, Any], lessons: list[dict[str, Any]], root: Any,
                   accepted: bool | None = None) -> list[str]:
    """The hook's entry: builds the vocabulary (a walk of the repo) only when `auto` is accepted (S6.1 A6)."""
    accepted = HELP_AUTO_ACCEPTED if accepted is None else accepted
    if str(table(cfg).get("help", "auto")) != "auto":
        return []
    vocab = Vocab.from_repo(root, cfg) if accepted else None
    return observe(profile, text, cfg, lessons, vocab, accepted=accepted)


def observe(profile: dict[str, Any], text: str, cfg: dict[str, Any], lessons: list[dict[str, Any]],
            vocab: Vocab | None, accepted: bool = HELP_AUTO_ACCEPTED) -> list[str]:
    """Score one prompt into the profile; return the lines for the user (at most one)."""
    if str(table(cfg).get("help", "auto")) != "auto":
        return []
    help_ = profile.setdefault("help", {})
    for key, val in (("level", "more"), ("source", "auto"), ("score", START), ("streak", 0), ("band", "more")):
        help_.setdefault(key, val)
    words = user_words(text)
    if words is not None:
        changed = (help_["level"], help_["source"]) != (words, "user")
        help_.update({"level": words, "source": "user", "proposed": None})
        if not changed:
            return []
        if accepted:
            return [f"Help level set to {words} from your words. To hand it back to guided mode's estimate: "
                    f"{GUIDE} auto"]
        others = " or ".join(x for x in ("more", "some", "less") if x != words)
        return [f"Help level set to {words} from your words; nothing else to run. To change it, say so, "
                f"or run {GUIDE} {others}."]  # no estimate to hand back while `auto` is off (S7 F8)
    if not accepted:
        # Once per install (S6.1): the profile is per clone, so the flag lives there.
        if help_.get("auto_off_said"):
            return []
        help_["auto_off_said"] = True
        return [f"Guided mode is not estimating your help level in this version, so it explains at `more`. "
                f"Say 'less help', or run {GUIDE} some (or less)."]
    signals = profile.setdefault("signals", {"novice": 0, "expert": 0, "neutral": 0})
    s = prompt_score(text, vocab)
    sig = has_signal(text, vocab)
    kind = "novice" if s > 0 else ("expert" if s < 0 else "neutral")
    signals[kind] = int(signals.get(kind, 0)) + 1
    step(help_, s, sig)
    if help_["source"] != "auto":
        return []
    target = help_["band"]
    if target == "less" and core_open(lessons, profile):
        target = "some"
    current = help_["level"]
    if ORDER[target] < ORDER[current]:
        help_.update({"level": target, "proposed": None})
        return [f"Guided mode will explain more from now on (help: {current} → {target}). To undo: "
                f"{GUIDE} {current}"]
    if ORDER[target] > ORDER[current]:
        if help_.get("proposed") == target:
            return []
        help_["proposed"] = target
        say = "say 'less help', or " if target == "less" else ""
        return [f"I can say less from now on: {say}run {GUIDE} {target}"]
    help_["proposed"] = None
    return []
