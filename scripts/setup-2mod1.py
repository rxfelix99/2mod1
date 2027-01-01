#!/usr/bin/env python3
# DTG: 202612291709 | STATUS: CURRENT
from __future__ import annotations

import argparse
import re
import secrets
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_overlay_root  # noqa: E402
from lib.dtg import now_dtg  # noqa: E402


def init_memory_git_repo(mem_dir: Path) -> None:
    if (mem_dir / ".git").exists():
        return
    subprocess.run(["git", "init", "-b", "main", str(mem_dir)], check=True, capture_output=True)
    subprocess.run(["git", "-C", str(mem_dir), "config", "user.name", "2mod1-user"], check=True)
    subprocess.run(["git", "-C", str(mem_dir), "config", "user.email", "user@example.invalid"], check=True)
    subprocess.run(["git", "-C", str(mem_dir), "add", "."], check=True)
    subprocess.run(
        ["git", "-C", str(mem_dir), "commit", "-m", "init: seed starter memory bank"],
        check=True,
        capture_output=True,
    )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Initialize git-ignored overlay/, skills, and FTS5 index.")
    parser.add_argument("--mode", choices=["1mod", "2mod"], default=None, help="Execution mode (default: 1mod on initial setup).")
    parser.add_argument("--harness", choices=["claude", "agy"], default=None, help="Default harness in 1mod (default: claude on initial setup).")
    parser.add_argument("--with-example-overlay", action="store_true", help="Copy overlay.example/ files.")
    parser.add_argument("--check", action="store_true", help="Run verification without mutating overlay/.")
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    overlay_root = resolve_overlay_root(root, cfg)

    if not args.check:
        overlay_root.mkdir(parents=True, exist_ok=True)
        (overlay_root / "personality").mkdir(parents=True, exist_ok=True)
        (overlay_root / "reviews").mkdir(parents=True, exist_ok=True)

        ovl_toml = overlay_root / "2mod1.overlay.toml"
        new_overlay = not ovl_toml.exists()  # D2: only a new overlay starts guided; an upgraded install does not

        watch_labels = ["overlay/2mod1.overlay.toml"]  # what this run writes, for the D19 record
        if args.with_example_overlay and (root / "overlay.example").is_dir():
            for item in (root / "overlay.example").iterdir():
                dest = overlay_root / item.name
                if item.is_dir():
                    if not dest.exists():
                        shutil.copytree(item, dest)
                        watch_labels.append(f"overlay/{item.name}/")
                elif not dest.exists():
                    shutil.copy2(item, dest)

        init_mode = args.mode or "1mod"
        init_harness = args.harness or "claude"
        if not ovl_toml.exists():
            dtg = now_dtg()
            ovl_toml.write_text(
                f"# DTG: {dtg}\n"
                "[workspace]\n"
                f'mode = "{init_mode}"\n'
                f'default_harness = "{init_harness}"\n\n'
                "[paths]\n"
                'memory_dir = "overlay/memory"\n'
                'personality_dir = "overlay/personality"\n'
                'projects_dir = "overlay/projects"\n'
                'reviews_dir = "overlay/reviews"\n'
                'watch_marker_file = "overlay/WATCH.md"\n',
                encoding="utf-8",
            )
        elif args.mode is not None or args.harness is not None:
            toml_text = ovl_toml.read_text(encoding="utf-8")
            if args.mode is not None:
                toml_text = re.sub(r'(?m)^mode\s*=\s*"[^"]*"', f'mode = "{args.mode}"', toml_text)
            if args.harness is not None:
                toml_text = re.sub(r'(?m)^default_harness\s*=\s*"[^"]*"', f'default_harness = "{args.harness}"', toml_text)
            ovl_toml.write_text(toml_text, encoding="utf-8")

        if new_overlay:
            text = ovl_toml.read_text(encoding="utf-8")
            if not re.search(r"(?m)^\s*\[\s*guidance\s*\]", text):
                ovl_toml.write_text(text.rstrip("\n") + '\n\n[guidance]\nlevel = "guided"\nhelp = "auto"\n',
                                    encoding="utf-8")

        # Copy personality templates if slots absent
        exec_a_dst = overlay_root / "personality" / "exec_a.md"
        exec_b_dst = overlay_root / "personality" / "exec_b.md"
        if not exec_a_dst.exists():
            shutil.copy2(root / "personality" / "solon.template.md", exec_a_dst)
        if not exec_b_dst.exists():
            shutil.copy2(root / "personality" / "scipio.template.md", exec_b_dst)

        # Seed memory repo
        mem_dst = overlay_root / "memory"
        if not mem_dst.exists():
            shutil.copytree(root / "memory", mem_dst)
        init_memory_git_repo(mem_dst)

        # Seed projects
        proj_dst = overlay_root / "projects"
        if not proj_dst.exists():
            proj_dst.mkdir(parents=True, exist_ok=True)
            shutil.copytree(root / "projects" / "_template", proj_dst / "_template")
            shutil.copytree(root / "projects" / "sample_onboarding", proj_dst / "sample_onboarding")

        # Initialize WATCH.md
        watch_dst = overlay_root / "WATCH.md"
        if not watch_dst.exists():
            agents = cfg.get("agents", {})
            first_watch = (
                agents.get("exec_a_name", "Solon")
                if args.harness == "agy"
                else agents.get("exec_b_name", "Scipio")
            )
            subprocess.run(
                [sys.executable, str(root / "scripts" / "watch.py"), "--set", first_watch],
                cwd=str(root),
                check=True,
                capture_output=True,
            )

        # Seed an empty overlay law: the bootstraps import it, and an absent import reads as a broken install
        law_dst = overlay_root / "OVERLAY_LAW.md"
        if not law_dst.exists():
            law_dst.write_text(
                f"<!-- DTG: {now_dtg()} -->\n"
                "# Overlay Law\n\n"
                "Your own rules for this workspace go here. `CLAUDE.md` and `GEMINI.md` load this file on every turn, "
                "after `AGENTS.md`; keep it within `overlay_law_max_bytes` (`scripts/verify-install.py` measures it). "
                "Upstream updates never touch it.\n\n"
                f"Load sentinel (probe only; keep as the last line): SENTINEL-OVERLAY-{secrets.token_hex(4)}\n",
                encoding="utf-8",
            )

        subprocess.run([sys.executable, str(root / "scripts" / "sync-skills.py")], cwd=str(root), check=True)
        subprocess.run(
            [sys.executable, str(root / "scripts" / "index-store.py"), "--rebuild"],
            cwd=str(root),
            check=True,
        )
        _record_watch(root, watch_labels)

    verify = subprocess.run([sys.executable, str(root / "scripts" / "verify-install.py")], cwd=str(root))
    if verify.returncode == 0 and not args.check:
        _print_first_lesson()
    return verify.returncode


def _print_first_lesson() -> None:
    """D14: at the guided level, the launch line that opens the first lesson, per harness in use."""
    from lib import guidance
    root, cfg, _ = load_config()
    if guidance.level_of(cfg)[0] != "guided":
        return
    ws = cfg.get("workspace", {})
    harnesses = ("claude", "agy") if ws.get("mode") == "2mod" else (ws.get("default_harness", "claude"),)
    lines = {"claude": 'claude "/guidance start"', "agy": 'agy -i "/guidance start"'}
    print("First lesson (from this folder): " + "   or   ".join(lines[h] for h in harnesses if h in lines))


def _record_watch(root: Path, labels: list[str]) -> None:
    """D19: setup writes the state-watch baseline, or records the overlay files it wrote (S6.1 A7)."""
    try:
        from lib import state_watch
        _, cfg, _ = load_config(root)
        state, _ = state_watch.load_state(root)
        if state == "first":
            state_watch.accept(root, cfg)
        else:  # a missing or damaged baseline is the user's to accept, never setup's (S7 F2)
            state_watch.record(root, cfg, labels)
    except Exception:  # the watch is a report, never a reason for setup to fail
        pass


def _main_with_offer() -> int:
    rc = main()
    if rc == 0:
        try:
            from lib.guidance import offer_after_script
            offer_after_script("setup-2mod1")  # guided, terminal only, stderr only (spec §4)
        except Exception:
            pass
    return rc


if __name__ == "__main__":
    raise SystemExit(_main_with_offer())
