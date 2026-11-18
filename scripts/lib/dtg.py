#!/usr/bin/env python3
# DTG: 202611180948 | STATUS: CURRENT
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

MD_DTG_RE = re.compile(r"^<!--\s*DTG:\s*(\d{12})\s*-->")
H1_DTG_RE = re.compile(r"^#\s+.*\((\d{12})\)")
YAML_DTG_RE = re.compile(r'^\s*dtg:\s*"?(\d{12})"?\s*$')
SCRIPT_DTG_RE = re.compile(r"^#\s*DTG:\s*(\d{12})\s*\|\s*STATUS:\s*CURRENT\b")


def now_dtg() -> str:
    return datetime.now().strftime("%Y%m%d%H%M")


def extract_dtg_from_text(text: str, is_script: bool = False) -> str | None:
    lines = text.splitlines()
    if not lines:
        return None
    if is_script:
        for line in lines[:3]:
            m = SCRIPT_DTG_RE.match(line.strip())
            if m:
                return m.group(1)
        return None
    for line in lines[:15]:
        s = line.strip()
        for rx in (MD_DTG_RE, H1_DTG_RE, YAML_DTG_RE):
            m = rx.match(s)
            if m:
                return m.group(1)
    return None


def validate_dtg_file(path: Path) -> tuple[bool, str | None]:
    text = path.read_text(encoding="utf-8")
    is_script = path.suffix in {".py", ".sh"}
    dtg = extract_dtg_from_text(text, is_script=is_script)
    if not dtg:
        return False, None
    try:
        datetime.strptime(dtg, "%Y%m%d%H%M")
    except ValueError:
        return False, dtg
    return True, dtg
