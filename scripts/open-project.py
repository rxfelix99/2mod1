#!/usr/bin/env python3
# DTG: 202612311526 | STATUS: CURRENT
from __future__ import annotations

import argparse
import importlib.util
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config  # noqa: E402


def _load_audit_module():
    path = Path(__file__).resolve().parent / "audit-project.py"
    spec = importlib.util.spec_from_file_location("audit_project", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Open a 2mod1 project and return structured verdict.")
    parser.add_argument("slug", help="Project slug.")
    args = parser.parse_args(argv)

    root, cfg, _ = load_config()
    slug = args.slug.lstrip("#")
    if cfg.get("stores", {}).get("project_store") == "custom":
        cmd = cfg.get("stores", {}).get("open_project_cmd", "").strip()
        if cmd:
            return subprocess.run([cmd, slug], cwd=str(root)).returncode

    audit_mod = _load_audit_module()
    res = audit_mod.audit_one_project(root, cfg, slug)
    if res.get("archived"):
        print(f"{res['verdict']} ({slug})")
        print("Next: none (project archived; nothing to run)")
        if res["findings"]:
            print("Findings:")
            for f in res["findings"]:
                print(f"  - {f}")
        return 1 if res["verdict"] == "NEEDS REPAIR" else 0
    next_sn = next((sn for sn, info in res.get("plan_steps", {}).items() if not info["done"]), None)
    if next_sn:
        info = res["plan_steps"][next_sn]
        print(f"{res['verdict']} ({slug})")
        print(f"Next: {next_sn} — {info['title']} | Run on: {info['run_on'] or 'unspecified'}")
    else:
        print(f"{res['verdict']} ({slug})")
        print("Next: none (all planned steps marked ✅)")

    if res["findings"]:
        print("Findings:")
        for f in res["findings"]:
            print(f"  - {f}")
        return 1 if res["verdict"] == "NEEDS REPAIR" else 0
    return 0


def _main_with_offer() -> int:
    rc = main()
    if rc == 0:
        try:
            from lib.guidance import offer_after_script
            offer_after_script("open-project")  # guided, terminal only, stderr only (spec §4)
        except Exception:
            pass
    return rc


if __name__ == "__main__":
    raise SystemExit(_main_with_offer())
