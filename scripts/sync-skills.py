#!/usr/bin/env python3
# DTG: 202612171555 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_overlay_root  # noqa: E402

FRONTMATTER_RE = re.compile(r"^---\n(.*?)\n---\n(.*)$", re.DOTALL)


def parse_frontmatter(text: str) -> tuple[str, str]:
    m = FRONTMATTER_RE.match(text)
    if not m:
        return "", text
    return m.group(1), m.group(2)


def extract_harness_scope(fm: str) -> str:
    for line in fm.splitlines():
        if line.strip().startswith("harness:"):
            val = line.split(":", 1)[1].strip().strip('"').strip("'")
            if val in {"both", "agy", "claude"}:
                return val
    return "both"


def render_skill(fm: str, body: str, target: str, exec_name: str, twin_path: str | None) -> str:
    lines = []
    has_metadata = False
    for line in fm.splitlines():
        if line.strip().startswith("harness:"):
            continue
        if line.strip() == "metadata:":
            has_metadata = True
        lines.append(line)
    if not has_metadata:
        lines.append("metadata:")
    lines.append(f'  harness: "{exec_name}"')
    if twin_path:
        lines.append(f'  twin: "{twin_path}"')
    return "---\n" + "\n".join(lines) + "\n---\n" + body.lstrip("\n")


def collect_skills(root: Path, cfg: dict) -> dict[str, Path]:
    core_dir = root / "skills"
    overlay_root = resolve_overlay_root(root, cfg)
    ovl_dir = overlay_root / "skills"
    overrides = set(cfg.get("overlay", {}).get("override_skills", []))

    skills: dict[str, Path] = {}
    if core_dir.is_dir():
        for entry in sorted(core_dir.iterdir()):
            if entry.is_dir() and (entry / "SKILL.md").is_file():
                skills[entry.name] = entry

    if ovl_dir.is_dir():
        for entry in sorted(ovl_dir.iterdir()):
            if not entry.is_dir() or not (entry / "SKILL.md").is_file():
                continue
            if entry.name in skills and entry.name not in overrides:
                raise RuntimeError(
                    f"OVERLAY_COLLISION: overlay skill {entry.name!r} collides with core "
                    "and is not listed in [overlay] override_skills"
                )
            skills[entry.name] = entry
    return skills


def expected_outputs(root: Path, cfg: dict) -> dict[Path, str]:
    skills = collect_skills(root, cfg)
    agents = cfg.get("agents", {})
    a_name = agents.get("exec_a_name", "Solon")
    b_name = agents.get("exec_b_name", "Scipio")

    outputs: dict[Path, str] = {}
    for name, src_dir in skills.items():
        raw = (src_dir / "SKILL.md").read_text(encoding="utf-8")
        fm, base_body = parse_frontmatter(raw)
        scope = extract_harness_scope(fm)

        agy_body = (src_dir / "SKILL.agy.md").read_text(encoding="utf-8") if (src_dir / "SKILL.agy.md").is_file() else base_body
        claude_body = (src_dir / "SKILL.claude.md").read_text(encoding="utf-8") if (src_dir / "SKILL.claude.md").is_file() else base_body

        agy_out = root / ".agents" / "skills" / name / "SKILL.md"
        claude_out = root / ".claude" / "skills" / name / "SKILL.md"

        if scope in {"both", "agy"}:
            twin = f".claude/skills/{name}/SKILL.md" if scope == "both" else None
            outputs[agy_out] = render_skill(fm, agy_body, "agy", a_name, twin)
        if scope in {"both", "claude"}:
            twin = f".agents/skills/{name}/SKILL.md" if scope == "both" else None
            outputs[claude_out] = render_skill(fm, claude_body, "claude", b_name, twin)
    return outputs


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Compile canonical skills/ into .claude/skills/ and .agents/skills/.")
    parser.add_argument("--check", action="store_true", help="Verify generated skill twins match canonical sources.")
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    try:
        outputs = expected_outputs(root, cfg)
    except RuntimeError as exc:
        print(str(exc), file=sys.stderr)
        return 2

    if args.check:
        mismatches = []
        for path, expected in outputs.items():
            if not path.is_file() or path.read_text(encoding="utf-8") != expected:
                mismatches.append(str(path.relative_to(root)))
        if mismatches:
            print(f"SKILL_PARITY_FAIL: {len(mismatches)} file(s) out of sync: {', '.join(mismatches)}", file=sys.stderr)
            return 1
        print(f"SKILL_PARITY_OK: {len(outputs)} rendered skill file(s) in sync")
        return 0

    for base in [root / ".agents" / "skills", root / ".claude" / "skills"]:
        if base.exists():
            shutil.rmtree(base)
        base.mkdir(parents=True, exist_ok=True)

    for path, content in outputs.items():
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")

    print(f"SYNCED: {len(outputs)} skill file(s) generated into .agents/skills/ and .claude/skills/")
    return 0


def _main_with_offer() -> int:
    rc = main()
    if rc == 0:
        try:
            from lib.guidance import offer_after_script
            offer_after_script("sync-skills")  # guided, terminal only, stderr only (spec §4)
        except Exception:
            pass
    return rc


if __name__ == "__main__":
    raise SystemExit(_main_with_offer())
