#!/usr/bin/env python3
# DTG: 202612030917 | STATUS: CURRENT
"""Fetch an .ics itinerary feed and write the read-only `ics_travel/1` cache.

Usage:
    ICS_FEED_URL=... python3 overlay/scripts/fetch-ics.py   # feed URL from the environment
    python3 overlay/scripts/fetch-ics.py --url URL           # overrides ICS_FEED_URL
    python3 overlay/scripts/fetch-ics.py --file export.ics   # local export, no network
    ... [--cache PATH]                                       # default .2mod1/cache/ics_travel.json

A private feed URL usually embeds its access token, so this script treats it as a
secret: it is never written to the cache, printed or logged, not even on error.
Only https (or webcal, which is fetched as https) is accepted; 20 s timeout, 5 MB cap.
The cache is written atomically (temp file + rename).
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import tempfile
import urllib.error
import urllib.request
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ics_lib  # noqa: E402

TIMEOUT_S = 20
MAX_BYTES = 5 * 1024 * 1024
ENV_VAR = "ICS_FEED_URL"


class FetchError(RuntimeError):
    """A fetch failure whose message is safe to print (never contains the URL)."""


def normalize_url(url: str) -> str:
    url = url.strip()
    low = url.lower()
    if low.startswith("webcal://"):
        return "https://" + url[len("webcal://"):]
    if low.startswith("https://"):
        return url
    raise FetchError("feed URL must use https:// or webcal:// (URL not shown)")


def fetch_url(url: str) -> str:
    req = urllib.request.Request(normalize_url(url), headers={"User-Agent": "2mod1-ics-travel/1"})
    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT_S) as resp:  # noqa: S310 (https enforced)
            body = resp.read(MAX_BYTES + 1)
    except urllib.error.HTTPError as exc:
        raise FetchError(f"feed returned HTTP {exc.code} (URL not shown)") from None
    except urllib.error.URLError as exc:
        kind = type(exc.reason).__name__ if exc.reason is not None else "URLError"
        raise FetchError(f"feed unreachable: {kind} (URL not shown)") from None
    except (TimeoutError, OSError) as exc:
        raise FetchError(f"feed fetch failed: {type(exc).__name__} (URL not shown)") from None
    if len(body) > MAX_BYTES:
        raise FetchError(f"feed larger than {MAX_BYTES // (1024 * 1024)} MB; refused")
    return body.decode("utf-8", errors="replace")


def write_atomic(path: Path, doc: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".ics_travel.", suffix=".tmp", dir=str(path.parent))
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as fh:
            json.dump(doc, fh, indent=1, ensure_ascii=False)
            fh.write("\n")
        os.replace(tmp, path)
    except BaseException:
        if os.path.exists(tmp):
            os.unlink(tmp)
        raise


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description="Fetch an .ics feed into the ics_travel/1 cache.")
    src = ap.add_mutually_exclusive_group()
    src.add_argument("--url", help=f"feed URL (overrides ${ENV_VAR}); treated as a secret")
    src.add_argument("--file", help="local .ics file instead of a URL")
    ap.add_argument("--cache", help="cache path (default: <workspace>/.2mod1/cache/ics_travel.json)")
    args = ap.parse_args(argv)

    cache = Path(args.cache) if args.cache else ics_lib.default_cache_path()
    try:
        if args.file:
            p = Path(args.file)
            if p.stat().st_size > MAX_BYTES:
                raise FetchError(f"file larger than {MAX_BYTES // (1024 * 1024)} MB; refused")
            text, source = p.read_text(encoding="utf-8", errors="replace"), "file"
        else:
            url = args.url or os.environ.get(ENV_VAR, "")
            if not url:
                raise FetchError(f"no feed: set ${ENV_VAR}, or pass --url or --file")
            text, source = fetch_url(url), "url"
    except FetchError as exc:
        print(f"fetch-ics: {exc}", file=sys.stderr)
        return 1
    except OSError as exc:
        print(f"fetch-ics: cannot read file: {type(exc).__name__}", file=sys.stderr)
        return 1

    doc = ics_lib.build_cache(text, source)
    write_atomic(cache, doc)
    print(f"fetch-ics: wrote {len(doc['events'])} event(s), skipped {doc['skipped']} malformed, "
          f"source={source}, synced_at={doc['synced_at']} -> {cache}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
