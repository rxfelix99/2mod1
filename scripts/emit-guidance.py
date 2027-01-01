#!/usr/bin/env python3
# DTG: 202701010110 | STATUS: CURRENT
"""Guided-mode hint entry, registered beside run-hook.py (#2mod1_guided_mode spec §1, §3 to §6).

At the standard level, or in a headless run (TWOMOD1_HEADLESS=1), it prints nothing and writes nothing.
At guided it prints one document per stream: Claude Code `{"systemMessage": ...}` (the user sees it, the
model does not); Antigravity `{"injectSteps": [...]}` under the fixed label, or `{}`. It never sets a
decision and always exits 0, so a fault here cannot block a turn.
"""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402

EVENTS = ["session_start", "user_prompt_submit", "user_prompt_expansion", "post_tool_use", "pre_invocation"]


CUE = "[2mod1 tutor] "
# The session-start line (R5): it names the off switch in every guided session (spec §12 words the first one).
GREETING = ("Guided mode is on. Say hello to start the tour, or run `python3 scripts/guide-user.py level off` "
            "to turn it off.")
BANNER = ("Guided mode is on (help: {help}). Off: `python3 scripts/guide-user.py level off` · how much it says: "
          "`python3 scripts/guide-user.py help {other}`.")


def _banner(cfg: dict, first: bool, profile: dict | None = None) -> str:
    from lib import guidance
    if first:
        return GREETING
    shown = guidance.help_shown(cfg, profile)
    return BANNER.format(help=shown, other="less" if shown.split(",")[0] == "more" else "more")


def _clamp(cue: str, limit: int = 300) -> str:
    """Spec §14: a tutor cue is at most 300 B; a longer one loses its tail, never its lesson id."""
    raw = cue.encode()
    return cue if len(raw) <= limit else raw[:limit - 3].decode(errors="ignore") + "..."


class Tutor:
    """The tutor's share of one hook call: the first-session cue and lesson offers (spec §9, §12)."""

    def __init__(self, root: Path, cfg: dict, guide) -> None:
        from lib import curriculum, guidance
        self.root, self.cfg, self.guide, self.cur = root, cfg, guide, curriculum
        try:
            self.lessons = curriculum.load_curriculum(root, cfg)
        except Exception:  # a broken lesson file costs the tutor, never the turn
            self.lessons = []
        self.profile = curriculum.migrate_profile(guidance.load_profile(root) or {}, self.lessons)
        self.dirty = False
        self.help_cue: str | None = None

    def first_session_new(self) -> bool:
        return (self.cur.find(self.lessons, "first-session") is not None
                and self.cur.state_of(self.profile, "first-session") == "new")

    def _offer(self, lid: str) -> None:
        if self.cur.state_of(self.profile, lid) == "new":
            self.profile["lessons"][lid] = {"state": "offered"}
            self.dirty = True

    def first_cue(self) -> str | None:
        if not self.first_session_new() or not self.guide.session.once("cue.first-session"):
            return None
        self._offer("first-session")
        ask = " Ask once how they would like to be addressed." if self.cur.should_ask_name(self.profile) else ""
        return (CUE + "Guided mode is on and this user's first session has not run. Greet them as lesson "
                "first-session says (read it: `python3 scripts/guide-user.py lesson show first-session`), "
                "following the guidance skill." + ask)  # 260 B with the ask, under §14's 300 B

    def session_cue(self, first: str | None) -> str | None:
        """G1: once per session, the rules for questions about 2mod1. The first-session cue already names the skill."""
        if not self.lessons or not self.guide.session.once("cue.session-rules") or first is not None:
            return None
        return (CUE + "Guided mode is on. For a question about 2mod1 or its packs, load the `guidance` skill first: cite "
                "its sources, and say \"not covered in the lessons or the manual\" when none answers. Copy each labelled "
                "guidance block whole for the user. Do other work as usual.")  # under §14's 300 B

    def lesson_offer(self, text: str) -> tuple[list[str], str | None]:
        chain = self.cur.pull_forward(self.lessons, self.profile, text)
        if not chain:
            return [], None
        target, first = chain[-1], chain[:-1]
        pre = f" (first: {', '.join(x['title'] for x in first)})" if first else ""
        entry = {"id": "lesson." + target["id"], "kind": "lesson",
                 "text": (f"Lesson \u201c{target['title']}\u201d covers this{pre}. Ask for it, or read it: "
                          f"python3 scripts/guide-user.py lesson show {target['id']}")}
        hints = self.guide.pick([entry])
        if not hints:
            return [], None
        self._offer(target["id"])
        unmet = f"; unmet first: {', '.join(x['id'] for x in first)}" if first else ""
        cue = (CUE + f"The user's question matches lesson {target['id']}{unmet}. Offer it; read it with "
               f"`python3 scripts/guide-user.py lesson show {target['id']}` and cite it as [lesson:{target['id']}].")
        return hints, _clamp(cue)

    def help_line(self, text: str) -> list[str]:
        """Spec §10: score the prompt into the profile; at most one line for the user."""
        from lib import estimator
        try:
            lines = estimator.observe_prompt(self.profile, text, self.cfg, self.lessons, self.root)
        except Exception:  # the estimate is never worth a failed hook
            return []
        after = self.profile.get("help") or {}
        if after.get("source") == "user" and estimator.user_words(text) is not None:  # also a restated level (C6)
            # S7 F8: the model never sees the user's line on Claude Code, so it ran `help` too (a second ask)
            self.help_cue = (CUE + f"The user's words already set the help level to {after.get('level')} in their "
                             "learner profile. It is done: do not run `python3 scripts/guide-user.py help`; "
                             "just carry on at that level.")
        from lib import guidance
        if str(guidance.table(self.cfg).get("help", "auto")) == "auto":
            self.dirty = True
        return lines

    def save(self) -> None:
        if self.dirty:
            from lib import guidance
            guidance.save_profile(self.root, self.profile)
            from lib import state_watch
            state_watch.record(self.root, self.cfg, [state_watch.PROFILE_LABEL])


def _watch(root: Path, cfg: dict, harness: str) -> str | None:
    from lib import state_watch
    try:
        return state_watch.session_start(root, cfg, harness)
    except Exception:
        return None


def _hints(guide, event: str, harness: str, payload: dict, root: Path, cfg: dict) -> tuple[list[str], list[str]]:
    """(hints for the user, cues for the model)."""
    tutor = Tutor(root, cfg, guide)
    hints: list[str] = []
    cues: list[str] = []
    try:
        if harness == "claude":
            if event == "session_start":
                watch = _watch(root, cfg, harness)
                hints = [m for m in (watch, _banner(cfg, tutor.first_session_new(), tutor.profile)) if m]
            elif event == "user_prompt_submit":
                guide.session.new_turn()
                prompt = str(payload.get("prompt") or "")
                cue = tutor.first_cue()
                rules = tutor.session_cue(cue)
                hints = tutor.help_line(prompt) + guide.topics(prompt)
                offer, lesson_cue = tutor.lesson_offer(prompt) if cue is None else ([], None)
                hints += offer
                cues = [c for c in (cue, rules, tutor.help_cue, lesson_cue) if c]
            elif event == "user_prompt_expansion":
                hints = guide.after(str(payload.get("command_name") or ""), ("command", "skill"))
            elif event == "post_tool_use" and payload.get("tool_name") == "Skill":
                tool_input = payload.get("tool_input") or {}
                hints = guide.after(str(tool_input.get("skill") or ""), ("skill",)) if isinstance(tool_input, dict) else []
        elif event == "pre_invocation":
            try:
                first = int(payload.get("invocationNum", 0)) == 0
            except (TypeError, ValueError):
                first = False
            if first:
                guide.session.new_turn()
                text = str(payload.get("lastUserInput") or "")
                watch = _watch(root, cfg, harness) if guide.session.once("watch.reported") else None
                cue = tutor.first_cue()
                rules = tutor.session_cue(cue)
                hints = (([watch] if watch else []) + tutor.help_line(text) + guide.take_pending_skills()
                         + guide.topics(text))
                offer, lesson_cue = tutor.lesson_offer(text) if cue is None else ([], None)
                hints += offer
                cues = [c for c in (cue, rules, tutor.help_cue, lesson_cue) if c]
    finally:
        tutor.save()
    return hints, cues


HOOK_EVENT = {"session_start": "SessionStart", "user_prompt_submit": "UserPromptSubmit"}


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="2mod1 guided-mode hints (prints nothing at the standard level).")
    parser.add_argument("event", choices=EVENTS)
    parser.add_argument("--harness", choices=["claude", "agy"], required=True)
    args = parser.parse_args(argv)

    root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
    from lib import guidance  # after the config: the standard level returns before this import's work

    if not guidance.active(cfg, warn_stream=sys.stderr):
        return 0
    quiet = "{}\n" if args.harness == "agy" else ""
    try:
        raw = sys.stdin.read() if not sys.stdin.isatty() else ""
        payload = json.loads(raw) if raw.strip() else {}
        if not isinstance(payload, dict):
            raise ValueError("payload is not an object")
        guide = guidance.Guide(root, cfg, args.harness, guidance.session_id(payload, args.harness))
        hints, cues = _hints(guide, args.event, args.harness, payload, root, cfg)
        guide.session.save()
    except Exception:  # a hint is never worth a failed hook
        sys.stdout.write(quiet)
        return 0
    if not hints and not cues:
        sys.stdout.write(quiet)
    elif args.harness == "claude":
        doc: dict = {"systemMessage": "\n\n".join(hints)} if hints else {}
        if cues and args.event in HOOK_EVENT:
            doc["hookSpecificOutput"] = {"hookEventName": HOOK_EVENT[args.event], "additionalContext": "\n".join(cues)}
        print(json.dumps(doc) if doc else "", end="\n" if doc else "")
    else:
        steps = [{"systemMessage": {"systemMessage": guidance.agy_text(hints)}}] if hints else []
        steps += [{"systemMessage": {"systemMessage": c}} for c in cues]
        print(json.dumps({"injectSteps": steps}))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
