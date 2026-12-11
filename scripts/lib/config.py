#!/usr/bin/env python3
# DTG: 202612111344 | STATUS: CURRENT
from __future__ import annotations

import os
from pathlib import Path
from typing import Any

try:
    import tomllib  # type: ignore[import-not-found]
except ModuleNotFoundError:  # Python 3.9 / 3.10 fallback
    tomllib = None  # type: ignore[assignment]


def _strip_comment(line: str) -> str:
    in_double = False
    in_single = False
    escaped = False
    for idx, ch in enumerate(line):
        if escaped:
            escaped = False
            continue
        if ch == "\\" and in_double:
            escaped = True
            continue
        if ch == '"' and not in_single:
            in_double = not in_double
        elif ch == "'" and not in_double:
            in_single = not in_single
        elif ch == "#" and not in_double and not in_single:
            return line[:idx]
    return line


def _parse_scalar(raw: str) -> Any:
    val = raw.strip()
    if val == "true":
        return True
    if val == "false":
        return False
    if val.startswith('"') and val.endswith('"') and len(val) >= 2:
        inner = val[1:-1]
        return bytes(inner, "utf-8").decode("unicode_escape")
    if val.startswith("'") and val.endswith("'") and len(val) >= 2:
        return val[1:-1]
    if val.startswith("[") and val.endswith("]"):
        inner = val[1:-1].strip()
        if not inner:
            return []
        items: list[Any] = []
        buf: list[str] = []
        in_double = False
        in_single = False
        escaped = False
        for ch in inner:
            if escaped:
                buf.append(ch)
                escaped = False
                continue
            if ch == "\\" and in_double:
                buf.append(ch)
                escaped = True
                continue
            if ch == '"' and not in_single:
                in_double = not in_double
                buf.append(ch)
            elif ch == "'" and not in_double:
                in_single = not in_single
                buf.append(ch)
            elif ch == "," and not in_double and not in_single:
                token = "".join(buf).strip()
                if token:
                    items.append(_parse_scalar(token))
                buf = []
            else:
                buf.append(ch)
        tail = "".join(buf).strip()
        if tail:
            items.append(_parse_scalar(tail))
        return items
    try:
        return int(val)
    except ValueError:
        pass
    try:
        return float(val)
    except ValueError:
        pass
    raise ValueError(f"Unsupported TOML scalar: {raw!r}")


def _fallback_toml_loads(text: str) -> dict[str, Any]:
    data: dict[str, Any] = {}
    current_section: dict[str, Any] = data
    lines = text.splitlines()
    idx = 0
    while idx < len(lines):
        cleaned = _strip_comment(lines[idx]).strip()
        idx += 1
        if not cleaned:
            continue
        if cleaned.startswith("[") and cleaned.endswith("]"):
            sec_name = cleaned[1:-1].strip()
            parts = [p.strip() for p in sec_name.split(".") if p.strip()]
            target = data
            for part in parts:
                if part not in target or not isinstance(target[part], dict):
                    target[part] = {}
                target = target[part]
            current_section = target
            continue
        if "=" not in cleaned:
            raise ValueError(f"Invalid TOML line: {cleaned!r}")
        key, raw_val = cleaned.split("=", 1)
        key = key.strip()
        raw_val = raw_val.strip()
        if raw_val.startswith("[") and not raw_val.endswith("]"):
            buf = [raw_val]
            while idx < len(lines):
                nxt = _strip_comment(lines[idx]).strip()
                idx += 1
                if not nxt:
                    continue
                buf.append(nxt)
                if nxt.endswith("]"):
                    break
            raw_val = " ".join(buf)
        current_section[key] = _parse_scalar(raw_val)
    return data


def loads_toml(text: str) -> dict[str, Any]:
    if tomllib is not None:
        return tomllib.loads(text)
    return _fallback_toml_loads(text)


def deep_merge(base: dict[str, Any], override: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, val in override.items():
        if isinstance(val, dict) and isinstance(merged.get(key), dict):
            merged[key] = deep_merge(merged[key], val)
        else:
            merged[key] = val
    return merged


HARD_STOP_LISTS = ("protected_paths", "protected_read_paths", "banned_bash_regex", "banned_mcp_args",
                   "unbounded_search_roots")


def merge_hard_stops(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    """Overlay `[hard_stops]` lists add to the shipped defaults; `<list>_remove` drops a default on purpose."""
    merged = dict(base)
    for key, val in overlay.items():
        if key.endswith("_remove") and key[: -len("_remove")] in HARD_STOP_LISTS:
            continue
        if key in HARD_STOP_LISTS and isinstance(val, list) and isinstance(base.get(key), list):
            merged[key] = list(base[key]) + [v for v in val if v not in base[key]]
        else:
            merged[key] = val
    for key in HARD_STOP_LISTS:
        drop = overlay.get(f"{key}_remove")
        if isinstance(drop, list) and isinstance(merged.get(key), list):
            merged[key] = [v for v in merged[key] if v not in drop]
    return merged


def find_repo_root(start: Path | None = None) -> Path:
    cur = (start or Path.cwd()).resolve()
    for candidate in [cur, *cur.parents]:
        if (candidate / "2mod1.toml").is_file():
            return candidate
    return cur


def resolve_overlay_root(root: Path, cfg: dict[str, Any]) -> Path:
    env_override = os.environ.get("TWOMOD1_OVERLAY", "").strip()
    rel = env_override or cfg.get("workspace", {}).get("overlay_root", "overlay")
    p = Path(rel)
    return p if p.is_absolute() else (root / p)


def load_config(root: Path | None = None) -> tuple[Path, dict[str, Any], Path | None]:
    repo_root = find_repo_root(root)
    base_path = repo_root / "2mod1.toml"
    cfg = loads_toml(base_path.read_text(encoding="utf-8"))
    overlay_root = resolve_overlay_root(repo_root, cfg)
    overlay_toml = overlay_root / "2mod1.overlay.toml"
    if overlay_toml.is_file():
        ovl_cfg = loads_toml(overlay_toml.read_text(encoding="utf-8"))
        ovl_hs = ovl_cfg.pop("hard_stops", None)
        cfg = deep_merge(cfg, ovl_cfg)
        if isinstance(ovl_hs, dict):
            cfg["hard_stops"] = merge_hard_stops(cfg.get("hard_stops", {}), ovl_hs)
        return repo_root, cfg, overlay_toml
    return repo_root, cfg, None


def resolve_path(root: Path, cfg: dict[str, Any], key: str) -> Path:
    rel = cfg.get("paths", {}).get(key, "")
    p = Path(rel)
    return p if p.is_absolute() else (root / p)
