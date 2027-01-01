#!/usr/bin/env python3
# DTG: 202701010110 | STATUS: CURRENT
"""The tutor's transcript checker (#2mod1_guided_mode R2 as amended by D21, spec §9): every 2mod1 fact in a
reply is cited, and every command comes from a cited source.

Sources (D21), and only these: `[lesson:<id>]`; `[manual:<path>#<anchor>]` where the path is a manual file
under `docs/`, the `README.md` or a pack's `packs/<name>/README.md`; `[output:<subcommand ...>]`, the output
of a `guide-user.py` call in the session (passed in as `outputs`; a read-only call not passed in is run).
Code, skills, config and general harness knowledge are not sources (NOT_A_SOURCE).

Each code span (inline backticks or a fenced line) is a claim. A command must fill a `commands` template of a
cited lesson (only `{named}` placeholders) or appear word for word in a cited manual section or output; any
other span must appear in a cited source or fill a cited template. A claim with no citation in the reply is
UNCITED. Not claims: a cite written in backticks, an evidence tag (`[measured]`, `[inferred]`), the offer of
`/remember-session`, which the guidance skill makes, and a labelled hint copied whole from `hints`, the blocks the
hooks gave in the session (an invented or altered hint is checked like any text). Prose without code spans is not checked (a stated limit); "not covered" with no claim passes.
Standard library only.
"""
from __future__ import annotations

import posixpath
import re
import subprocess
import sys
from pathlib import Path
from typing import Any

LESSON_CITE_RE = re.compile(r"\[lesson:([a-z0-9][a-z0-9-]*)\]")
MANUAL_CITE_RE = re.compile(r"\[manual:([^\]\s#]+)(?:#([^\]\s]*))?\]")
OUTPUT_CITE_RE = re.compile(r"\[output:(?:(?:python3?\s+)?(?:\S*/)?guide-user\.py\s+)?([^\]]+)\]")
TICKED_CITE_RE = re.compile(r"`(\[(?:lesson|manual|output):[^\]`\n]+\])`")
NOT_CLAIMS = frozenset(("[measured]", "[inferred]", "/remember-session"))
SOURCE_PATH_RE = re.compile(r"^(?:docs/.+\.md|README\.md|packs/[^/]+/README\.md)$")
GUIDE_SUBCOMMANDS = frozenset("level help mute unmute profile lesson name pack watch advice".split())
INLINE_RE = re.compile(r"`([^`\n]+)`")
FENCE_RE = re.compile(r"^(```|~~~)")
COMMAND_HEAD_RE = re.compile(r"^(?:python3?|claude|agy|git|bash|sh|\./)\b|^\S*scripts/\S+\.py\b")
# A span is a command when its program (the first word after any VAR=value prefix, cut at shell syntax) is a
# shell command, a script, or a path to an executable (S6.1 A2 and its re-review). A synopsis such as
# `level [guided|standard]` names no program, so its `|` does not make it a command.
SHELL_WORDS = frozenset("""agy awk bash brew cat cd chmod chown claude cp curl dd defaults echo env export find git
    grep kill launchctl ln ls mkdir mv node nohup npm npx open osascript perl pip pip3 python python3 rm rsync ruby
    scp sed sh source sqlite3 ssh sudo tee touch wget xargs zsh""".split())
ASSIGN_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=\S*$")
PROGRAM_CUT_RE = re.compile(r"[|;&<>`(]|\$\(")
# A filled placeholder is one plain word, or one quoted string, with no shell syntax in either.
PLACEHOLDER_RE = r"(?:\"[^\"$`\\]*\"|'[^']*'|[^\s;&|<>`$()'\"]+)"
# A name may also be several unquoted words: guide-user.py joins them. Letters and inner hyphens only.
NAME_WORD = r"[^\W\d_]+(?:-[^\W\d_]+)*"
NAME_PLACEHOLDER_RE = rf"(?:{PLACEHOLDER_RE}|{NAME_WORD}(?: {NAME_WORD})*)"
# A substitution runs a command wherever it sits.
SUBSTITUTION_RE = re.compile(r"`|\$\(|<\(|>\(")
# Program names that are also English words. Alone, or followed by an article or `of` and plain words
# ("open the file", "source of truth"), they are prose; anything else after them is a command.
PROSE_WORDS = frozenset("cat defaults echo export open source".split())
PROSE_NEXT = frozenset("a an the this that these those your its their of".split())
PLAIN_WORD_RE = re.compile(r"^[A-Za-z]+(?:['-][A-Za-z]+)*[,.:?]?$")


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
    return re.compile("^" + "".join(NAME_PLACEHOLDER_RE if p == "{name}" else
                                    PLACEHOLDER_RE if re.fullmatch(r"\{[a-z_]+\}", p) else re.escape(p)
                                    for p in parts) + "$")


def _program(span: str) -> str:
    words = span.split()
    while words and ASSIGN_RE.match(words[0]):
        words = words[1:]
    return PROGRAM_CUT_RE.split(words[0], 1)[0] if words else ""


def _is_prose(span: str) -> bool:
    words = span.split()
    if not words or words[0] not in PROSE_WORDS:
        return False
    if len(words) == 1:
        return True
    if len(words) < 3 or words[1] not in PROSE_NEXT:
        return False
    # A one-letter word after the article reads as a file name (`cat a b`), so it stays a command.
    return all(PLAIN_WORD_RE.match(w) and len(w.rstrip(",.:?")) > 1 for w in words[2:])


def is_command(span: str) -> bool:
    if SUBSTITUTION_RE.search(span):
        return True
    prog = _program(span)
    if not prog or _is_prose(span):
        return False
    if COMMAND_HEAD_RE.match(prog) or prog in SHELL_WORDS or prog.endswith((".py", ".sh")):
        return True
    # A path to an executable (`/bin/rm`, `./x`), not a slash command such as `/guidance`.
    return prog.startswith("./") or (prog.startswith("/") and "/" in prog[1:])


def _norm(text: str) -> str:
    return " ".join(text.split())


def _output_text(root: Path, words: list[str], outputs: list[dict[str, Any]] | None) -> str | None:
    """The session's output of `guide-user.py <words...>`, or of a read-only call run now; None if neither."""
    given = [str(o.get("text") or "") for o in outputs or []
             if str(o.get("args") or "").split()[:len(words)] == words]
    if given:
        return "\n".join(given)
    try:
        from lib.consent import _read_only
    except Exception:
        return None
    if not _read_only(["scripts/guide-user.py", *words]):
        return None
    try:
        proc = subprocess.run([sys.executable, str(root / "scripts" / "guide-user.py"), *words],
                              capture_output=True, text=True, cwd=str(root), timeout=30)
    except (OSError, subprocess.SubprocessError):
        return None
    return proc.stdout if proc.returncode in (0, 1) else None


def _without_given_hints(text: str, hints: list[str] | None) -> str:
    """The reply without each paragraph that is, word for word, a labelled hint the session was given."""
    from lib.guidance import LABEL
    given = {_norm(LABEL + part) for h in hints or [] for part in _norm(str(h)).split(LABEL)[1:]}
    if not given:
        return text
    return "\n\n".join(p for p in re.split(r"\n[ \t]*\n", text) if _norm(p) not in given)


def check_reply(text: str, lessons: list[dict[str, Any]], root: Path,
                outputs: list[dict[str, Any]] | None = None, hints: list[str] | None = None) -> list[str]:
    """Findings for one reply. `outputs`: the session's guide-user.py results, as {"args", "text"}; `hints`: the
    labelled hint blocks its hooks gave."""
    text = TICKED_CITE_RE.sub(r"\1", _without_given_hints(text, hints))
    findings: list[str] = []
    by_id = {x["id"]: x for x in lessons}
    cited = []
    for lid in LESSON_CITE_RE.findall(text):
        if lid in by_id:
            cited.append(by_id[lid])
        else:
            findings.append(f"UNKNOWN_SOURCE: lesson {lid!r} does not exist")
    manual_text = []
    from lib.catalogue_lint import anchor_section
    for rel, frag in MANUAL_CITE_RE.findall(text):
        rel = posixpath.normpath(rel)  # the allow-list judges where the path lands, not how it is spelled (C1)
        if not SOURCE_PATH_RE.match(rel):
            findings.append(f"NOT_A_SOURCE: {rel!r} is not a manual file, the README or a pack README (D21)")
            continue
        p = (root / rel).resolve()
        if not (root.resolve() in p.parents and p.is_file()):
            findings.append(f"UNKNOWN_SOURCE: manual {rel!r} is not a file in the repo")
            continue
        section = anchor_section(root, f"{rel}#{frag}" if frag else rel)
        if section is None:
            findings.append(f"UNKNOWN_SOURCE: manual {rel}#{frag} names no heading in that file")
        else:
            manual_text.append(section)
    output_text = []
    for raw in OUTPUT_CITE_RE.findall(text):
        words = raw.split()
        if not words or words[0] not in GUIDE_SUBCOMMANDS:
            findings.append(f"UNKNOWN_SOURCE: output {raw!r} names no scripts/guide-user.py subcommand")
            continue
        out = _output_text(root, words, outputs)
        if out is None:
            findings.append(f"UNKNOWN_SOURCE: no session output of scripts/guide-user.py {raw}, and it is not read-only")
        else:
            output_text.append(out)
    quoted = _norm("\n".join(manual_text + output_text))
    sources = _norm("\n".join([x["text"] for x in cited] + manual_text + output_text))
    templates = [_template_re(c) for x in cited for c in x["commands"]]
    for span in claims(text):
        norm = _norm(span)
        if norm in NOT_CLAIMS:
            continue
        if not cited and not manual_text and not output_text:
            findings.append(f"UNCITED: {span!r} states a 2mod1 fact or command with no [lesson:], [manual:] "
                            "or [output:] cite")
        elif any(t.match(norm) for t in templates):
            continue
        elif is_command(norm):
            if norm not in quoted:
                findings.append(f"COMMAND_NOT_IN_SOURCE: {span!r} fills no command template of a cited lesson "
                                "and is not quoted from a cited manual section or output")
        elif norm not in sources:
            findings.append(f"NOT_IN_SOURCE: {span!r} is not in the cited sources")
    return findings
