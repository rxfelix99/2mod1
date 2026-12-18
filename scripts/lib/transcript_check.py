#!/usr/bin/env python3
# DTG: 202612180911 | STATUS: CURRENT
"""The tutor's transcript checker (#2mod1_guided_mode R2, spec §9): every 2mod1 fact in a reply is cited, and
every command comes from a cited lesson's command template.

A reply cites sources as `[lesson:<id>]` or `[manual:<path>#<anchor>]`. Each code span (inline backticks or a
fenced line) is a claim: a command must match a `commands` template of a cited lesson, filling only
`{named}` placeholders; any other span must appear in a cited lesson or manual file. A claim with no citation
in the reply is UNCITED. Prose without code spans is not checked (a stated limit); "not covered in the
lessons or the manual" with no claim passes. Standard library only.
"""
from __future__ import annotations

import re
from pathlib import Path
from typing import Any

LESSON_CITE_RE = re.compile(r"\[lesson:([a-z0-9][a-z0-9-]*)\]")
MANUAL_CITE_RE = re.compile(r"\[manual:([^\]\s#]+)(?:#[^\]\s]*)?\]")
INLINE_RE = re.compile(r"`([^`\n]+)`")
FENCE_RE = re.compile(r"^(```|~~~)")
COMMAND_HEAD_RE = re.compile(r"^(?:python3?|claude|agy|git|bash|sh|\./)\b|^\S*scripts/\S+\.py\b")


def claims(text: str) -> list[str]:
    out: list[str] = []
    in_fence = False
    prose: list[str] = []
    for line in text.splitlines():
        if FENCE_RE.match(line.strip()):
            in_fence = not in_fence
            continue
        if in_fence:
            if line.strip():
                out.append(line.strip())
        else:
            prose.append(line)
    out += [m.strip() for m in INLINE_RE.findall("\n".join(prose)) if m.strip()]
    return out


def _template_re(template: str) -> re.Pattern:
    parts = re.split(r"(\{[a-z_]+\})", " ".join(template.split()))
    return re.compile("^" + "".join(r"\S+" if re.fullmatch(r"\{[a-z_]+\}", p) else re.escape(p)
                                    for p in parts) + "$")


def is_command(span: str) -> bool:
    return bool(COMMAND_HEAD_RE.match(span)) and " " in span.strip()


def check_reply(text: str, lessons: list[dict[str, Any]], root: Path) -> list[str]:
    findings: list[str] = []
    by_id = {x["id"]: x for x in lessons}
    cited = []
    for lid in LESSON_CITE_RE.findall(text):
        if lid in by_id:
            cited.append(by_id[lid])
        else:
            findings.append(f"UNKNOWN_SOURCE: lesson {lid!r} does not exist")
    manual_text = []
    for rel in MANUAL_CITE_RE.findall(text):
        p = (root / rel).resolve()
        if root.resolve() in p.parents and p.is_file():
            manual_text.append(p.read_text(encoding="utf-8", errors="replace"))
        else:
            findings.append(f"UNKNOWN_SOURCE: manual {rel!r} is not a file in the repo")
    sources = "\n".join([x["text"] for x in cited] + manual_text)
    templates = [_template_re(c) for x in cited for c in x["commands"]]
    for span in claims(text):
        norm = " ".join(span.split())
        if not cited and not manual_text:
            findings.append(f"UNCITED: {span!r} states a 2mod1 fact or command with no [lesson:] or [manual:] cite")
        elif is_command(norm):
            if not any(t.match(norm) for t in templates):
                findings.append(f"COMMAND_NOT_TEMPLATED: {span!r} matches no command template of a cited lesson")
        elif span not in sources:
            findings.append(f"NOT_IN_SOURCE: {span!r} is not in the cited lessons or manual sections")
    return findings
