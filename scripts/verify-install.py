#!/usr/bin/env python3
# DTG: 202612221412 | STATUS: CURRENT
from __future__ import annotations

import argparse
import json
import re
import sqlite3
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_overlay_root, resolve_path  # noqa: E402

SENTINEL_FILES = {
    "AGENTS.md": "SENTINEL-AGENTS-",
    "CLAUDE.md": "SENTINEL-CLAUDE-",
    "GEMINI.md": "SENTINEL-GEMINI-",
    ".agents/rules/roleplay_law.md": "SENTINEL-ROLEPLAY-",
    ".agents/rules/projects_law.md": "SENTINEL-PROJECTS-",
    ".agents/rules/workflow_law.md": "SENTINEL-WORKFLOW-",
    ".agents/rules/output_versions_law.md": "SENTINEL-OUTPUT_VERSIONS-",
    ".agents/rules/delegation_law.md": "SENTINEL-DELEGATION-",
}


PARENT_LAW_NAMES = ("CLAUDE.md", "AGENTS.md", "GEMINI.md", ".claude/CLAUDE.md")


def find_parent_law(repo_root: Path) -> list[Path]:
    """Law files in folders above the workspace. Claude Code loads CLAUDE.md from every parent folder, so a
    workspace cloned inside another project inherits that project's rules and skews any evaluation."""
    found: list[Path] = []
    home = Path.home().resolve()
    for parent in repo_root.resolve().parents:
        for rel in PARENT_LAW_NAMES:
            if parent == home and rel.startswith(".claude/"):
                continue  # ~/.claude/CLAUDE.md is the user's global file: it loads in every folder, nested or not
            cand = parent / rel
            if cand.is_file():
                found.append(cand)
    return found


def verify_workspace(root: Path | None = None) -> dict:
    repo_root, cfg, overlay_toml = load_config(root)
    caps = cfg.get("caps", {})
    overlay_root = resolve_overlay_root(repo_root, cfg)

    errors: list[str] = []
    warnings: list[str] = [
        f"NESTED_WORKSPACE: {p} sits above this workspace and is loaded into every session; "
        "clone 2mod1 into your home folder (cd ~) to evaluate it alone"
        for p in find_parent_law(repo_root)
    ]
    sentinels: dict[str, str] = {}
    byte_sizes: dict[str, int] = {}

    for rel, prefix in SENTINEL_FILES.items():
        p = repo_root / rel
        if not p.is_file():
            errors.append(f"MISSING_FILE: {rel}")
            continue
        raw = p.read_bytes()
        byte_sizes[rel] = len(raw)
        text = raw.decode("utf-8", errors="replace")
        m = re.search(rf"{re.escape(prefix)}[A-Za-z0-9_-]+", text)
        if not m:
            errors.append(f"MISSING_SENTINEL: {rel} ({prefix}*)")
        else:
            sentinels[rel] = m.group(0)

    cap_checks = [
        ("AGENTS.md", int(caps.get("agents_md_max_bytes", 15000))),
        ("CLAUDE.md", int(caps.get("bootstrap_max_bytes", 5000))),
        ("GEMINI.md", int(caps.get("bootstrap_max_bytes", 5000))),
        (".agents/rules/roleplay_law.md", int(caps.get("roleplay_law_max_bytes", 5000))),
    ]
    for rel, limit in cap_checks:
        size = byte_sizes.get(rel, 0)
        if size > limit:
            errors.append(f"CAP_EXCEEDED: {rel} {size} B > {limit} B")

    overlay_files = {
        "OVERLAY_LAW.md": overlay_root / "OVERLAY_LAW.md",
        "WATCH.md": resolve_path(repo_root, cfg, "watch_marker_file"),
        "exec_a.md": resolve_path(repo_root, cfg, "personality_dir") / "exec_a.md",
        "exec_b.md": resolve_path(repo_root, cfg, "personality_dir") / "exec_b.md",
    }
    overlay_presence: dict[str, bool] = {}
    overlay_sizes: dict[str, int] = {}
    for label, p in overlay_files.items():
        present = p.is_file()
        overlay_presence[label] = present
        if present:
            sz = len(p.read_bytes())
            overlay_sizes[label] = sz
            rel = str(p.relative_to(repo_root)) if p.is_relative_to(repo_root) else str(p)
            byte_sizes[rel] = sz

    if overlay_sizes.get("OVERLAY_LAW.md", 0) > int(caps.get("overlay_law_max_bytes", 10500)):
        errors.append("CAP_EXCEEDED: overlay/OVERLAY_LAW.md")
    if overlay_sizes.get("WATCH.md", 0) > int(caps.get("watch_md_max_bytes", 500)):
        errors.append("CAP_EXCEEDED: overlay/WATCH.md")
    for slot in ("exec_a.md", "exec_b.md"):
        if overlay_sizes.get(slot, 0) > int(caps.get("personality_max_bytes", 8000)):
            errors.append(f"CAP_EXCEEDED: {slot}")

    expanded_agy = (
        byte_sizes.get("GEMINI.md", 0)
        + overlay_sizes.get("exec_a.md", 0)
        + overlay_sizes.get("WATCH.md", 0)
        + overlay_sizes.get("OVERLAY_LAW.md", 0)
    )
    rule_max = int(caps.get("rule_file_max_bytes", 24000))
    if expanded_agy > rule_max:
        errors.append(f"AGY_EXPANDED_CAP_EXCEEDED: GEMINI.md+includes {expanded_agy} B > {rule_max} B")

    always_on_claude = (
        byte_sizes.get("AGENTS.md", 0)
        + byte_sizes.get("CLAUDE.md", 0)
        + byte_sizes.get(".agents/rules/roleplay_law.md", 0)
        + overlay_sizes.get("exec_b.md", 0)
        + overlay_sizes.get("WATCH.md", 0)
        + overlay_sizes.get("OVERLAY_LAW.md", 0)
    )
    always_on_agy = (
        byte_sizes.get("AGENTS.md", 0)
        + byte_sizes.get("GEMINI.md", 0)
        + byte_sizes.get(".agents/rules/roleplay_law.md", 0)
        + overlay_sizes.get("exec_a.md", 0)
        + overlay_sizes.get("WATCH.md", 0)
        + overlay_sizes.get("OVERLAY_LAW.md", 0)
    )
    max_always_on = int(caps.get("always_on_max_bytes", 55000))
    if always_on_claude > max_always_on:
        errors.append(f"ALWAYS_ON_CAP_EXCEEDED: claude {always_on_claude} B > {max_always_on} B")
    if always_on_agy > max_always_on:
        errors.append(f"ALWAYS_ON_CAP_EXCEEDED: agy {always_on_agy} B > {max_always_on} B")

    # Twin parity check
    sync_proc = subprocess.run(
        [sys.executable, str(repo_root / "scripts" / "sync-skills.py"), "--check"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    if sync_proc.returncode != 0:
        errors.append(f"SKILL_PARITY: {(sync_proc.stderr or sync_proc.stdout).strip()}")

    # Watch check
    watch_proc = subprocess.run(
        [sys.executable, str(repo_root / "scripts" / "watch.py"), "--status"],
        cwd=str(repo_root),
        capture_output=True,
        text=True,
    )
    if watch_proc.returncode != 0:
        errors.append(f"WATCH_ERROR: {(watch_proc.stderr or watch_proc.stdout).strip()}")

    # FTS5 smoke check
    fts_ok = False
    try:
        conn = sqlite3.connect(":memory:")
        conn.execute("CREATE VIRTUAL TABLE t USING fts5(body)")
        conn.execute("INSERT INTO t VALUES ('epistemic')")
        row = conn.execute("SELECT body FROM t WHERE t MATCH 'epistemic'").fetchone()
        conn.close()
        fts_ok = row is not None
    except sqlite3.Error as exc:
        errors.append(f"FTS5_ERROR: {exc}")

    return {
        "ok": len(errors) == 0,
        "overlay_toml": _shown(overlay_toml, repo_root) if overlay_toml else None,
        "overlay_presence": overlay_presence,
        "always_on_claude_bytes": always_on_claude,
        "always_on_agy_bytes": always_on_agy,
        "always_on_max_bytes": max_always_on,
        "agy_expanded_bytes": expanded_agy,
        "agy_expanded_max_bytes": rule_max,
        "sentinels": sentinels,
        "watch_status": watch_proc.stdout.strip(),
        "skill_parity_ok": sync_proc.returncode == 0,
        "skill_parity": sync_proc.stdout.strip(),
        "fts5_ok": fts_ok,
        "errors": errors,
        "warnings": warnings,
    }


def _shown(path: Path, root: Path) -> str:
    """Repo-relative when inside the repo; absolute for an overlay relocated with $TWOMOD1_OVERLAY."""
    try:
        return str(path.relative_to(root))
    except ValueError:
        return str(path)


def _state_watch_line() -> str | None:
    """At guided only (standard output stays byte-identical): the state-watch report, if anything changed."""
    try:
        from lib import guidance, state_watch
        root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
        if guidance.level_of(cfg)[0] != "guided":
            return None
    except Exception:
        return None
    try:
        state, changed = state_watch.check(root, cfg)
        has_copy = state_watch.load_baseline(root) is not None
    except Exception as exc:  # D19 makes the watch the guarantee: a watch that cannot run says so (S6.1 T4)
        return (f"state watch: could not be read ({type(exc).__name__}); "
                "check with python3 scripts/guide-user.py watch status")
    if state in ("missing", "damaged"):  # S7 F2: a lost baseline is reported, with or without changes
        return "state watch: " + state_watch.report(changed, problem=state, has_copy=has_copy)
    return "state watch: " + state_watch.report(changed) if state == "ok" and changed else None


def _guidance_line() -> tuple[str, str | None]:
    """One line at both levels (R5): the live guidance level, the help level and the commands that change them."""
    from lib import guidance
    root, cfg, _ = load_config(Path(__file__).resolve().parents[1])
    level, warning = guidance.level_of(cfg)
    other = "standard" if level == "guided" else "guided"
    try:
        prof = guidance.load_profile(root)
    except Exception:
        prof = None
    shown = guidance.help_shown(cfg, prof)  # never `auto` alone while it does not estimate (S7 F8)
    other_help = "more" if shown.split(",")[0] in ("some", "less") else "less"  # never the level in effect (S6.1 T2)
    return (f"guidance: level={level} help={shown} "
            f"(change: python3 scripts/guide-user.py level {other} ; python3 scripts/guide-user.py help {other_help})",
            warning)


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify 2mod1 installation, sentinels, byte caps, and parity.")
    parser.add_argument("--json", action="store_true", help="Emit JSON report.")
    args = parser.parse_args(argv)

    report = verify_workspace()
    if args.json:
        print(json.dumps(report, indent=2))
    else:
        status = "VERIFY_OK" if report["ok"] else "VERIFY_FAIL"
        print(
            f"{status}: claude_always_on={report['always_on_claude_bytes']}B "
            f"agy_always_on={report['always_on_agy_bytes']}B "
            f"(max {report['always_on_max_bytes']}B) fts5={report['fts5_ok']}"
        )
        cap = report["always_on_max_bytes"]
        print(
            f"headroom: claude={cap - report['always_on_claude_bytes']}B "
            f"agy={cap - report['always_on_agy_bytes']}B of {cap}B always-on; "
            f"agy_expanded={report['agy_expanded_max_bytes'] - report['agy_expanded_bytes']}B "
            f"of {report['agy_expanded_max_bytes']}B (GEMINI.md+includes)"
        )
        if report["skill_parity_ok"]:
            print(f"skill_parity: OK ({report['skill_parity']})")
        else:
            print("skill_parity: FAIL (see ERROR: SKILL_PARITY below)")
        print(f"watch: {report['watch_status']}")
        print(f"overlay: {report['overlay_presence']}")
        line, warning = _guidance_line()
        print(line)
        if warning:
            print(f"  WARN: {warning}", file=sys.stderr)
        watch_line = _state_watch_line()
        if watch_line:
            print(watch_line)
        for warn in report["warnings"]:
            print(f"  WARN: {warn}", file=sys.stderr)
        if report["errors"]:
            for err in report["errors"]:
                print(f"  ERROR: {err}", file=sys.stderr)
    return 0 if report["ok"] else 1


def _main_with_offer() -> int:
    rc = main()
    if rc == 0:
        try:
            from lib.guidance import offer_after_script
            offer_after_script("verify-install")  # guided, terminal only, stderr only (spec §4)
        except Exception:
            pass
    return rc


if __name__ == "__main__":
    raise SystemExit(_main_with_offer())
