#!/usr/bin/env python3
# DTG: 202612291651 | STATUS: CURRENT
"""Stdlib-only RFC 5545 (.ics) parser for the ics-travel overlay pack.

Python 3.9+, no third-party packages. Parses VEVENT components into the
normalized `ics_travel/1` cache schema. Feed text is untrusted data: it is
sanitized here and never interpreted as instruction anywhere in the pack.

Contract:
* Unfolds continuation lines (CRLF, CR or LF followed by one space or tab).
* Unescapes TEXT values (\\n, \\N, \\, \\; \\\\).
* DTSTART/DTEND forms: VALUE=DATE (all-day), ...Z (UTC), TZID=Area/City
  (resolved with zoneinfo). Floating times, unknown TZIDs and Windows zone
  names are kept naive and flagged. VTIMEZONE blocks are ignored.
* RRULE is not expanded: the first occurrence is kept with flag
  `rrule_not_expanded` and the raw rule string.
* A malformed VEVENT (no DTSTART, unparseable or out-of-range date) is skipped and counted;
  the parser never raises on bad input.
"""
from __future__ import annotations

import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from typing import Optional

try:  # zoneinfo is stdlib from 3.9, but some platforms lack the tz database.
    from zoneinfo import ZoneInfo, ZoneInfoNotFoundError
except ImportError:  # pragma: no cover - only on stripped-down interpreters
    ZoneInfo = None  # type: ignore[assignment,misc]
    ZoneInfoNotFoundError = KeyError  # type: ignore[assignment,misc]

SCHEMA = "ics_travel/1"
CACHE_NAME = "ics_travel.json"
DESCRIPTION_CAP = 500
TEXT_CAP = 300  # summary and location

_DATE_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})$")
_DATETIME_RE = re.compile(r"^(\d{4})(\d{2})(\d{2})T(\d{2})(\d{2})(\d{2})(Z?)$")
_DURATION_RE = re.compile(
    r"^([+-])?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?$"
)


class MalformedEvent(ValueError):
    """A VEVENT that cannot be normalized; the caller skips and counts it."""


def unfold(text: str) -> list[str]:
    """Return logical content lines with RFC 5545 folding removed."""
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    out: list[str] = []
    for raw in text.split("\n"):
        if raw[:1] in (" ", "\t") and out:
            out[-1] += raw[1:]
        elif raw.strip():
            out.append(raw)
    return out


def _split_unquoted(s: str, sep: str) -> list[str]:
    parts, buf, quoted = [], [], False
    for ch in s:
        if ch == '"':
            quoted = not quoted
        if ch == sep and not quoted:
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(ch)
    parts.append("".join(buf))
    return parts


def parse_content_line(line: str) -> tuple:
    """Split `NAME;PARAM=V:value` into (NAME, {PARAM: V}, value)."""
    quoted = False
    for i, ch in enumerate(line):
        if ch == '"':
            quoted = not quoted
        elif ch == ":" and not quoted:
            head, value = line[:i], line[i + 1:]
            break
    else:
        raise ValueError("content line without ':'")
    pieces = _split_unquoted(head, ";")
    name = pieces[0].strip().upper()
    params: dict = {}
    for p in pieces[1:]:
        if "=" in p:
            k, v = p.split("=", 1)
            params[k.strip().upper()] = v.strip().strip('"')
    return name, params, value


def unescape_text(value: str) -> str:
    out, i = [], 0
    while i < len(value):
        ch = value[i]
        if ch == "\\" and i + 1 < len(value):
            nxt = value[i + 1]
            out.append("\n" if nxt in "nN" else nxt)
            i += 2
        else:
            out.append(ch)
            i += 1
    return "".join(out)


def sanitize(value: Optional[str], cap: int) -> Optional[str]:
    """Strip control and invisible format characters and cap the length.

    Dropped: Cc except tab and newline, and all of Cf (bidi, zero-width and tag
    characters). Line and paragraph separators and lone surrogates become spaces, so
    a value cannot start a new line that lacks the "| " bar.
    """
    if value is None:
        return None
    out = []
    for ch in value:
        cat = unicodedata.category(ch)
        if cat == "Cf" or (cat == "Cc" and ch not in "\t\n"):
            continue
        out.append(" " if cat in ("Zl", "Zp", "Cs") else ch)
    clean = "".join(out).strip()
    if len(clean) > cap:
        clean = clean[: cap - 1].rstrip() + "…"
    return clean


def sanitize_event(event: dict) -> dict:
    """The event with every text field sanitized again: a cache may predate this sanitizer."""
    return {k: sanitize(v, DESCRIPTION_CAP) if isinstance(v, str) else v for k, v in event.items()}


def _zone(tzid: str):
    if ZoneInfo is None:
        return None
    try:
        return ZoneInfo(tzid)
    except (ZoneInfoNotFoundError, ValueError, OSError):
        return None


def parse_dt(value: str, params: dict) -> dict:
    """Normalize a DTSTART/DTEND value. Raises MalformedEvent when unparseable."""
    value = value.strip()
    flags: list = []
    if params.get("VALUE", "").upper() == "DATE" or _DATE_RE.match(value):
        m = _DATE_RE.match(value)
        if not m:
            raise MalformedEvent("bad DATE value")
        try:
            d = date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError as exc:
            raise MalformedEvent(str(exc)) from None
        return {"local": d.isoformat(), "utc": None, "all_day": True, "tzid": None,
                "flags": flags, "_base": d}
    m = _DATETIME_RE.match(value)
    if not m:
        raise MalformedEvent("bad DATE-TIME value")
    try:
        naive = datetime(*(int(m.group(i)) for i in range(1, 7)))
    except ValueError as exc:
        raise MalformedEvent(str(exc)) from None
    if m.group(7) == "Z":
        aware = naive.replace(tzinfo=timezone.utc)
        return {"local": aware.isoformat(), "utc": aware.isoformat(), "all_day": False,
                "tzid": "UTC", "flags": flags, "_base": aware}
    tzid = params.get("TZID")
    if not tzid:
        flags.append("floating_time")
        return {"local": naive.isoformat(), "utc": None, "all_day": False, "tzid": None,
                "flags": flags, "_base": naive}
    zone = _zone(tzid)
    if zone is None:
        flags.append("unknown_tzid")
        return {"local": naive.isoformat(), "utc": None, "all_day": False,
                "tzid": sanitize(tzid, 64), "flags": flags, "_base": naive}
    aware = naive.replace(tzinfo=zone)
    return {"local": aware.isoformat(), "utc": aware.astimezone(timezone.utc).isoformat(),
            "all_day": False, "tzid": tzid, "flags": flags, "_base": aware}


def parse_duration(value: str) -> timedelta:
    m = _DURATION_RE.match(value.strip())
    if not m or not any(m.group(i) for i in range(2, 7)):
        raise MalformedEvent("bad DURATION value")
    w, d, h, mi, s = (int(m.group(i) or 0) for i in range(2, 7))
    delta = timedelta(weeks=w, days=d, hours=h, minutes=mi, seconds=s)
    return -delta if m.group(1) == "-" else delta


def _shift(start: dict, delta: timedelta) -> dict:
    """End value derived from start + delta, keeping the start's zone semantics."""
    end = start["_base"] + delta
    utc = end.astimezone(timezone.utc).isoformat() if start["utc"] else None
    return {**start, "local": end.isoformat(), "utc": utc, "_base": end, "flags": []}


def _normalize(props: list) -> dict:
    first: dict = {}
    for name, params, value in props:
        first.setdefault(name, (params, value))
    if "DTSTART" not in first:
        raise MalformedEvent("VEVENT without DTSTART")
    start = parse_dt(first["DTSTART"][1], first["DTSTART"][0])
    end = None
    if "DTEND" in first:
        end = parse_dt(first["DTEND"][1], first["DTEND"][0])
    elif "DURATION" in first:
        end = _shift(start, parse_duration(first["DURATION"][1]))
    elif start["all_day"]:
        end = _shift(start, timedelta(days=1))
    flags = list(start["flags"])
    for f in (end or {}).get("flags", []):
        if f not in flags:
            flags.append(f)
    rrule = None
    if "RRULE" in first:
        rrule = sanitize(first["RRULE"][1], 200)
        flags.append("rrule_not_expanded")

    def text(key: str, cap: int) -> Optional[str]:
        return sanitize(unescape_text(first[key][1]), cap) if key in first else None

    return {
        "uid": sanitize(first["UID"][1], 200) if "UID" in first else None,
        "summary": text("SUMMARY", TEXT_CAP),
        "location": text("LOCATION", TEXT_CAP),
        "description": text("DESCRIPTION", DESCRIPTION_CAP),
        "start": start["local"],
        "end": end["local"] if end else None,
        "start_utc": start["utc"],
        "end_utc": end["utc"] if end else None,
        "all_day": start["all_day"],
        "tzid": start["tzid"],
        "rrule": rrule,
        "flags": flags,
    }


def instant(event: dict, field: str = "start") -> Optional[datetime]:
    """Comparable aware instant for an event's start or end (naive times read as local)."""
    utc = event.get(field + "_utc")
    if utc:
        return datetime.fromisoformat(utc)
    raw = event.get(field)
    if not raw:
        return None
    if event.get("all_day"):
        d = date.fromisoformat(raw)
        return datetime(d.year, d.month, d.day).astimezone(timezone.utc)
    return datetime.fromisoformat(raw).astimezone(timezone.utc)


def parse_ics(text: str) -> tuple:
    """Return (events sorted by start, skipped count). Never raises on bad input."""
    events: list = []
    skipped = 0
    stack: list = []
    props: Optional[list] = None
    for line in unfold(text):
        try:
            name, params, value = parse_content_line(line)
        except ValueError:
            continue
        if name == "BEGIN":
            stack.append(value.strip().upper())
            if stack[-1] == "VEVENT":
                if props is not None:  # nested or unterminated VEVENT
                    skipped += 1
                props = []
            continue
        if name == "END":
            comp = value.strip().upper()
            if stack and stack[-1] == comp:
                stack.pop()
            if comp == "VEVENT" and props is not None:
                try:
                    ev = _normalize(props)
                    instant(ev), instant(ev, "end")  # the sort and the query need both
                    events.append(ev)
                except (ValueError, OverflowError):  # MalformedEvent, or a date out of range
                    skipped += 1
                props = None
            continue
        # Only properties directly inside a VEVENT (not a nested VALARM) count.
        if props is not None and stack and stack[-1] == "VEVENT":
            props.append((name, params, value))
    if props is not None:  # VEVENT never closed
        skipped += 1
    events.sort(key=lambda e: instant(e) or datetime.max.replace(tzinfo=timezone.utc))
    return events, skipped


def default_cache_path() -> Path:
    """`<workspace>/.2mod1/cache/ics_travel.json`; the workspace holds `2mod1.toml`."""
    here = Path.cwd().resolve()
    for d in (here, *here.parents):
        if (d / "2mod1.toml").is_file():
            return d / ".2mod1" / "cache" / CACHE_NAME
    return here / ".2mod1" / "cache" / CACHE_NAME


def build_cache(text: str, source: str, now: Optional[datetime] = None) -> dict:
    """Build the `ics_travel/1` cache document. `source` is 'url' or 'file' only."""
    if source not in ("url", "file"):
        raise ValueError("source must be 'url' or 'file'")
    events, skipped = parse_ics(text)
    synced = (now or datetime.now(timezone.utc)).astimezone(timezone.utc)
    return {"schema": SCHEMA, "synced_at": synced.isoformat(), "source": source,
            "skipped": skipped, "events": events}
