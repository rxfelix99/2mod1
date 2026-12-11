#!/usr/bin/env python3
# DTG: 202612111343 | STATUS: CURRENT
from __future__ import annotations

import argparse
from collections import Counter
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402

POINTER_RE = re.compile(
    r"^\s*-\s*[🆕🛑⚠️\s]*\*{0,2}\s*(?:\[([^\]]+)\]\(([^)]+\.md)\)|\[\[([^\]]+)\]\])\*{0,2}(?:\s*(?:—|–|-|:)\s*(.*))?$"
)
# A record whose description, index label or index hook OPENS with "SUPERSEDED" is dead and never served.
# Only the opening counts: "superseded in part" or a mid-text mention leaves the record live.
SUPERSEDED_RE = re.compile(r"^[\W_]*SUPERSEDED\b")
IDENTIFIER_RE = re.compile(
    r"`([^`]+)`|"
    r"(#\w+)|"
    r"([\w.-]+(?:/[\w.-]+)+)|"
    r"(\b[\w-]+\.(?:py|sh|ajs|zsh|json|csv|md|toml)\b)"
)
ENTITY_WORD_RE = re.compile(r"[A-Za-z][A-Za-z0-9]{2,}")
ENTITY_QUOTED_RE = re.compile(r'["“]([A-Za-z][A-Za-z0-9-]{2,})["”]')
ENTITY_MAX_DF = 2
STOPWORDS = {
    "a", "an", "and", "are", "as", "at", "be", "by", "do", "for", "from", "has",
    "have", "how", "if", "in", "into", "is", "it", "its", "not", "of", "on", "or",
    "run", "that", "the", "this", "to", "use", "was", "what", "when", "where",
    "which", "who", "why", "will", "with", "you", "your",
}
HEADER_PREFIX = "[Contextual Memory Pointers — verify applicability; active SBS step takes precedence]:"


def extract_query_terms(text: str) -> tuple[set[str], set[str]]:
    exact_ids: set[str] = set()
    for m in IDENTIFIER_RE.finditer(text):
        for g in m.groups():
            if g:
                clean = g.strip("`'\",:;()").strip()
                if clean and not clean.startswith("http"):
                    exact_ids.add(clean.lower())
    prose_kws: set[str] = set()
    for w in re.findall(r"\b[A-Za-z_][A-Za-z0-9_-]{2,}\b", text):
        wl = w.lower()
        if wl not in STOPWORDS and wl not in exact_ids:
            prose_kws.add(wl)
    return exact_ids, prose_kws


def _get_description(mem_dir: Path, record_name: str) -> str:
    path = mem_dir / f"{record_name}.md"
    if not path.is_file():
        return ""
    in_fm = False
    for i, line in enumerate(path.read_text(encoding="utf-8", errors="replace").splitlines()):
        if i > 30:
            break
        s = line.strip()
        if s == "---":
            if not in_fm:
                in_fm = True
            else:
                break
            continue
        if in_fm and s.startswith("description:"):
            return s[len("description:"):].strip().strip("\"'")
    return ""


def is_superseded(label: str, hook: str, desc: str) -> bool:
    """True when the label, hook or description opens with SUPERSEDED."""
    return any(SUPERSEDED_RE.match(t or "") for t in (label, hook, desc))


def parse_index_records(mem_dir: Path) -> list[dict]:
    records: list[dict] = []
    if not mem_dir.is_dir():
        return records
    for idx_file in sorted(mem_dir.glob("INDEX_*.md")):
        if idx_file.name == "INDEX_archive.md":
            continue
        for line in idx_file.read_text(encoding="utf-8", errors="replace").splitlines():
            m = POINTER_RE.match(line)
            if not m:
                continue
            raw_target = m.group(2) or m.group(3)
            if not raw_target:
                continue
            name = re.sub(r"[^\w-]", "", Path(raw_target).name.removesuffix(".md"))
            if not name or name.startswith("INDEX_"):
                continue
            label = m.group(1) or name
            hook = (m.group(4) or "").strip()
            desc = _get_description(mem_dir, name)
            if is_superseded(label, hook, desc):
                continue
            records.append({
                "name": name,
                "label": label,
                "hook": hook,
                "description": desc,
                "home_index": idx_file.name,
            })
    return records


def _entity_candidates(text: str) -> set[str]:
    out: set[str] = set()
    for m in ENTITY_QUOTED_RE.finditer(text):
        out.add(m.group(1).lower())
    for m in ENTITY_WORD_RE.finditer(text):
        w = m.group(0)
        if not w[0].isupper():
            continue
        before = text[:m.start()].rstrip()
        clause_start = (not before) or before[-1] in ".;:!?—–(\"“+" or before.endswith(" -")
        nxt = re.match(r"\s+([A-Z][a-z])", text[m.end():])
        if w.isupper() or not w[1:].islower() or not clause_start or nxt:
            out.add(w.lower())
    return {w for w in out if w not in STOPWORDS}


def build_entity_terms(records: list[dict]) -> dict[str, set[str]]:
    haystacks: dict[str, str] = {}
    cands: dict[str, set[str]] = {}
    for r in records:
        hay = f"{r['name']} {r['label']} {r['hook']} {r['description']}"
        haystacks[r["name"]] = haystacks.get(r["name"], "") + " " + hay.lower()
        c = _entity_candidates(r["label"]) | _entity_candidates(r["hook"]) | _entity_candidates(r["description"])
        cands.setdefault(r["name"], set()).update(c)
    all_terms = set().union(*cands.values()) if cands else set()
    word_sets = {n: set(re.findall(r"[a-z0-9]+", h)) for n, h in haystacks.items()}
    df = {t: sum(1 for ws in word_sets.values() if t in ws) for t in all_terms}
    return {n: {t for t in c if df.get(t, 0) <= ENTITY_MAX_DF} for n, c in cands.items()}


def match_index_bullets(mem_dir: Path, prompt_text: str, limit: int = 5) -> list[str]:
    records = parse_index_records(mem_dir)
    if not records or not prompt_text.strip():
        return []
    entity_terms = build_entity_terms(records)
    exact_ids, prose_kws = extract_query_terms(prompt_text)
    prompt_words = set(prose_kws) | {i for i in exact_ids if re.fullmatch(r"[a-z0-9]+", i)}

    scored: dict[str, dict] = {}
    for r in records:
        r_name = r["name"]
        hay = f"{r_name} {r['label']} {r['hook']} {r['description']}".lower()
        entity_hits = prompt_words & entity_terms.get(r_name, set())
        matched_ids = sum(1 for ident in exact_ids if ident in hay)
        matched_ids += sum(1 for e in entity_hits if e not in exact_ids)
        matched_kws = sum(1 for kw in prose_kws if kw in hay and kw not in entity_hits)
        if matched_ids < 1 and matched_kws < 2:
            continue
        score = (matched_ids * 3) + matched_kws
        if r_name not in scored or score > scored[r_name]["score"]:
            item = dict(r)
            item["score"] = score
            scored[r_name] = item

    if not scored:
        return []
    ranked = sorted(scored.values(), key=lambda x: (x["score"], x["name"]), reverse=True)
    selected: list[str] = []
    idx_counts: Counter[str] = Counter()
    for cand in ranked:
        if idx_counts[cand["home_index"]] < 2:
            hook_text = cand["hook"] or cand["label"]
            selected.append(f"[{cand['home_index']}] - [[{cand['name']}]] — {hook_text}")
            idx_counts[cand["home_index"]] += 1
            if len(selected) >= limit:
                break
    return selected


def _extract_prompt_from_stdin(raw: str) -> str:
    if not raw:
        return ""
    try:
        obj = json.loads(raw)
        if isinstance(obj, dict):
            return str(obj.get("prompt") or obj.get("user_prompt") or obj.get("query") or "")
    except json.JSONDecodeError:
        pass
    return raw


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Match prompt keywords against memory_dir/INDEX_*.md.")
    parser.add_argument("--prompt", default="", help="Prompt text to match.")
    parser.add_argument("--limit", type=int, default=5)
    args = parser.parse_args(argv)

    prompt = args.prompt
    if not prompt and not sys.stdin.isatty():
        prompt = _extract_prompt_from_stdin(sys.stdin.read().strip())

    root, cfg, _ = load_config()
    mem_dir = resolve_path(root, cfg, "memory_dir")
    hits = match_index_bullets(mem_dir, prompt, limit=args.limit)
    if hits:
        print(HEADER_PREFIX)
        for h in hits:
            print(f"  {h}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
