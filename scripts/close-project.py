#!/usr/bin/env python3
# DTG: 202612311526 | STATUS: CURRENT
from __future__ import annotations

import argparse
import importlib.util
import os
import re
import shutil
import subprocess
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
from lib.config import load_config, resolve_path  # noqa: E402
from lib.dtg import now_dtg  # noqa: E402

DTG_LINE_RE = re.compile(r"\A(\s*)<!--\s*DTG:\s*\d{12}\s*-->")


RUN_BY_RE = re.compile(r"^\s*(?:[-*]\s+)?\*\*Run by:\*\*[ \t]*(.*?)[ \t]*$", re.MULTILINE)
STEP_ID_RE = re.compile(r"\bS\d+(?:\.\d+)?\b")
HEADING2_RE = re.compile(r"^##[ \t]")
DATED_HEADING2_RE = re.compile(r"^##[ \t]+\d{12}\b")


def _log_entries(audit, log_text: str) -> list[tuple[str, list[str]]]:
    """Level-2 entries of a log as (heading, body lines). A `##` line inside a fenced block is output, not a
    heading, except a dated `## YYYYMMDDTTTT` heading: it always starts an entry, so a fence an earlier entry
    left open cannot swallow the entries after it."""
    entries: list[tuple[str, list[str]]] = []
    fence: str | None = None
    for line in log_text.split("\n"):
        if HEADING2_RE.match(line) and (fence is None or DATED_HEADING2_RE.match(line)):
            fence = None
            entries.append((line, []))
            continue
        if fence is None:
            fence = audit.fence_open(line)
        elif audit.fence_closes(line, fence):
            fence = None
        if entries:
            entries[-1][1].append(line)
    return entries


def step_of(heading: str) -> str | None:
    """The step an entry closes: the first SN in its heading (`## 202612221430 · S1 (after S0)` closes S1)."""
    m = STEP_ID_RE.search(heading)
    return m.group(0) if m else None


def _fenced_output(audit, body: list[str]) -> bool:
    """True when the body holds a closed fenced block with at least one non-blank line inside."""
    fence: str | None = None
    inner: list[str] = []
    for line in body:
        if fence is None:
            fence, inner = audit.fence_open(line), []
            continue
        if audit.fence_closes(line, fence):
            if any(x.strip() for x in inner):
                return True
            fence = None
            continue
        inner.append(line)
    return False


def _has_run_by(audit, body: list[str]) -> bool:
    """A **Run by:** line outside any fenced block, naming someone (not blank, not a <placeholder>)."""
    for m in RUN_BY_RE.finditer(audit.unfenced("\n".join(body))):
        who = m.group(1).strip()
        if who and not (who.startswith("<") and who.endswith(">")):
            return True
    return False


def step_entries(audit, log_text: str, sn: str) -> list[list[str]]:
    return [body for head, body in _log_entries(audit, log_text) if step_of(head) == sn]


def step_evidence_errors(log_text: str, sn: str, log_name: str) -> list[str]:
    """A closed step needs one log entry for SN (`## YYYYMMDDTTTT · SN ✅`) that holds both a **Run by:** line
    naming who ran it and a non-empty fenced block of the step's output (workflow_law.md §IV-A-2)."""
    audit = _load_audit_module()
    entries = step_entries(audit, log_text, sn)
    if not entries:
        return [f"LOG_MISSING_STEP: {sn} lacks a level-2 heading in {log_name}"]
    run_by = [_has_run_by(audit, b) for b in entries]
    output = [_fenced_output(audit, b) for b in entries]
    if any(r and o for r, o in zip(run_by, output)):
        return []
    errors: list[str] = []
    if not any(run_by):
        errors.append(f"LOG_RUN_BY_MISSING: {sn} entry in {log_name} lacks a `**Run by:** <who ran it>` line outside its output")
    if not any(output):
        errors.append(f"LOG_EVIDENCE_MISSING: {sn} entry in {log_name} lacks a closed, non-empty fenced block of the step's output")
    if not errors:
        errors.append(f"LOG_EVIDENCE_SPLIT: {sn} has its **Run by:** line and its output in different entries of {log_name}; put both in one")
    return errors


def _load_audit_module():
    path = Path(__file__).resolve().parent / "audit-project.py"
    spec = importlib.util.spec_from_file_location("audit_project_close", path)
    mod = importlib.util.module_from_spec(spec)
    assert spec and spec.loader
    spec.loader.exec_module(mod)
    return mod


def _read_doc(p: Path) -> tuple[str, bytes]:
    """(text with LF line ends and no BOM, original bytes)."""
    raw = p.read_bytes()
    body = raw[3:] if raw.startswith(b"\xef\xbb\xbf") else raw
    return body.decode("utf-8").replace("\r\n", "\n"), raw


def _encode_like(text: str, original: bytes) -> bytes:
    """Encode text with the original's BOM and line ends (CRLF if the original used any)."""
    data = text.replace("\n", "\r\n") if b"\r\n" in original else text
    out = data.encode("utf-8")
    return (b"\xef\xbb\xbf" + out) if original.startswith(b"\xef\xbb\xbf") else out


def _bump_dtg(text: str, dtg: str) -> str:
    if DTG_LINE_RE.match(text):
        return DTG_LINE_RE.sub(lambda m: f"{m.group(1)}<!-- DTG: {dtg} -->", text, count=1)
    return f"<!-- DTG: {dtg} -->\n{text}"


def _replace_first(audit, pattern: re.Pattern, text: str, line: str) -> str | None:
    """Replace the first unfenced match of pattern with line; None when there is none."""
    m = pattern.search(audit.unfenced(text))
    return None if m is None else text[: m.start()] + line + text[m.end():]


def _insert_after(audit, pattern: re.Pattern, text: str, line: str) -> str | None:
    """Insert line after the first unfenced match of pattern (one blank line between); None when there is none."""
    m = pattern.search(audit.unfenced(text))
    return None if m is None else text[: m.end()] + f"\n\n{line}" + text[m.end():]


def _write_all(changes: dict[Path, bytes], originals: dict[Path, bytes]) -> None:
    """Write every file or none: stage each beside its target (keeping its mode), then rename each into place.
    A failure while staging leaves the targets untouched; a failure while renaming restores the ones renamed."""
    staged: dict[Path, Path] = {}
    try:
        for path, data in changes.items():
            tmp = path.with_name(f".{path.name}.archive-tmp")
            tmp.write_bytes(data)
            shutil.copymode(path, tmp)
            staged[path] = tmp
    except OSError:
        for tmp in staged.values():
            tmp.unlink(missing_ok=True)
        raise
    done: list[Path] = []
    try:
        for path, tmp in staged.items():
            os.replace(tmp, path)
            done.append(path)
    except OSError:
        _restore(done, originals)
        for path, tmp in staged.items():
            if path not in done:
                tmp.unlink(missing_ok=True)
        raise


def _restore(paths: list[Path], originals: dict[Path, bytes]) -> None:
    for path in paths:
        path.write_bytes(originals[path])


def archive_project(root: Path, cfg: dict, slug: str, rule11: str, dtg: str) -> int:
    """Canonical Archiving Sequence (projects_law.md §IV-A.7) in one defined format. Writes all four documents
    or none, then verifies the ARCHIVED verdict and restores the originals if it is not reached. Completes a
    project whose archive format is only partly present. Rule 11 itself is the agent's work: --rule11 records
    where the durable facts landed."""
    audit = _load_audit_module()
    proj_dir = resolve_path(root, cfg, "projects_dir") / slug
    pre = audit.audit_one_project(root, cfg, slug)
    if pre["verdict"] == "ARCHIVED":
        print(f"ARCHIVE_OK: {slug} already archived; nothing written.")
        return 0
    # A partly archived project may be completed; any other finding blocks the archive.
    refusals = [f for f in pre["findings"] if not f.startswith("ARCHIVE_")]
    open_steps = [sn for sn, info in pre.get("plan_steps", {}).items() if not info["done"]]
    if open_steps and not any(f.startswith("ARCHIVED_WITH_OPEN_STEPS") for f in refusals):
        refusals.append(f"OPEN_STEPS: {', '.join(open_steps)} not ✅ in plan (close each with --step first)")
    if pre.get("sbs_steps") and not any(f.startswith("ARCHIVED_SBS_NOT_EMPTY") for f in refusals):
        refusals.append(f"SBS_NOT_EMPTY: {', '.join(s['sn'] for s in pre['sbs_steps'])} still in SBS")
    files = {
        "readme": proj_dir / f"_README_{slug}.md",
        "plan": proj_dir / f"{slug}_plan.md",
        "sbs": proj_dir / f"{slug}_sbs.md",
        "log": proj_dir / f"{slug}_log.md",
    }
    if refusals and any(f.startswith(("MISSING_PROJECT_DIR", "MISSING_CORE_DOC")) for f in refusals):
        for r in refusals:
            print(f"ARCHIVE_REFUSED: {r}", file=sys.stderr)
        return 1
    texts: dict[str, str] = {}
    originals: dict[Path, bytes] = {}
    for k, path in files.items():
        texts[k], originals[path] = _read_doc(path)
    unlogged = [sn for sn in pre.get("plan_steps", {}) if not step_entries(audit, texts["log"], sn)]
    if unlogged:
        refusals.append(f"LOG_MISSING_STEP: {', '.join(unlogged)} lack a level-2 heading in {files['log'].name}")
    if audit.lifecycle_of(texts["readme"]) is None:
        refusals.append("LIFECYCLE_ROW_MISSING: README Properties table has no `| lifecycle | ... |` row")
    for k in ("readme", "plan", "sbs"):
        if not audit.H1_RE.search(audit.unfenced(texts[k])):
            refusals.append(f"TITLE_MISSING: {files[k].name} has no `# ` title line to put the archive line under")
    if refusals:
        for r in refusals:
            print(f"ARCHIVE_REFUSED: {r}", file=sys.stderr)
        return 1

    day = f"{dtg[0:4]}-{dtg[4:6]}-{dtg[6:8]}"
    status = f"::archive — archived {day}."
    new = dict(texts)
    r = new["readme"]
    r = _replace_first(audit, audit.LIFECYCLE_ROW_RE, r, "| lifecycle | ::archive |")
    r = (_replace_first(audit, audit.STATUS_ROW_RE, r, f"| status | {status} |")
         or r.replace("| lifecycle | ::archive |", f"| lifecycle | ::archive |\n| status | {status} |", 1))
    if not audit.ARCHIVE_BANNER_RE.search(audit.unfenced(r)):
        r = _insert_after(audit, audit.H1_RE, r, f"> **ARCHIVED {day}**")
    new["readme"] = r
    for k in ("plan", "sbs"):
        t = new[k]
        if not audit.ARCHIVE_STATUS_RE.search(audit.unfenced(t)):
            line = f"**Status:** {status}"
            t = _replace_first(audit, audit.STATUS_LINE_RE, t, line) or _insert_after(audit, audit.H1_RE, t, line)
        new[k] = t
    if not audit.ARCHIVE_LOG_RE.search(audit.unfenced(new["log"])):
        steps = ", ".join(pre.get("plan_steps", {}).keys())
        new["log"] = new["log"].rstrip("\n") + (
            f"\n\n## {dtg} — Project Archived\n- Steps closed: {steps}.\n- Rule 11: {rule11.strip()}\n"
        )
    changes = {files[k]: _encode_like(_bump_dtg(new[k], dtg), originals[files[k]])
               for k in files if new[k] != texts[k]}
    try:
        _write_all(changes, originals)
    except OSError as exc:
        print(f"ARCHIVE_FAIL: {slug}: {exc}; no document changed.", file=sys.stderr)
        return 1

    post = audit.audit_one_project(root, cfg, slug)
    if post["verdict"] != "ARCHIVED":
        _restore(list(changes), originals)
        print(f"ARCHIVE_FAIL: {slug} verdict {post['verdict']} after writing; originals restored:", file=sys.stderr)
        for f in post["findings"]:
            print(f"  - {f}", file=sys.stderr)
        return 1
    print(f"ARCHIVE_OK: {slug} archived {day}: README banner, lifecycle and status rows, plan and SBS status, log entry; audit verdict ARCHIVED.")
    return 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Verify step closure for a 2mod1 project.")
    parser.add_argument("slug", help="Project slug.")
    mode = parser.add_mutually_exclusive_group(required=True)
    mode.add_argument("--step", help="Step identifier (e.g. S0).")
    mode.add_argument("--archive", action="store_true", help="Archive the project once every step is closed.")
    parser.add_argument("--rule11", help="With --archive: where the durable facts landed (Rule 11).")
    parser.add_argument("--now", help=argparse.SUPPRESS)
    args = parser.parse_args(argv)
    if args.archive and not (args.rule11 or "").strip():
        parser.error("--archive needs --rule11 naming where the durable facts landed")
    if args.rule11 and not args.archive:
        parser.error("--rule11 is used only with --archive")
    dtg = args.now or now_dtg()
    if not re.fullmatch(r"\d{12}", dtg):
        parser.error("--now takes YYYYMMDDTTTT")

    root, cfg, _ = load_config()
    slug = args.slug.lstrip("#")
    if cfg.get("stores", {}).get("project_store") == "custom":
        cmd = cfg.get("stores", {}).get("close_project_cmd", "").strip()
        if cmd:
            tail = ["--archive", "--rule11", args.rule11] if args.archive else ["--step", args.step]
            return subprocess.run([cmd, slug, *tail], cwd=str(root)).returncode

    if args.archive:
        return archive_project(root, cfg, slug, args.rule11, dtg)

    proj_dir = resolve_path(root, cfg, "projects_dir") / slug
    plan_p = proj_dir / f"{slug}_plan.md"
    sbs_p = proj_dir / f"{slug}_sbs.md"
    log_p = proj_dir / f"{slug}_log.md"
    errors: list[str] = []

    if not proj_dir.is_dir():
        print(f"ERROR: missing project dir {proj_dir}", file=sys.stderr)
        return 1

    sn = args.step.strip()
    sn_re = re.escape(sn)
    if not log_p.is_file():
        errors.append(f"LOG_MISSING_STEP: {sn} lacks a level-2 heading in {log_p.name}")
    else:
        errors.extend(step_evidence_errors(log_p.read_text(encoding="utf-8"), sn, log_p.name))

    if not plan_p.is_file():
        errors.append(f"MISSING_PLAN: {plan_p.name}")
    else:
        plan_text = plan_p.read_text(encoding="utf-8")
        if not re.search(rf"^- {sn_re}(?!\.\d)[.:][ \t]+✅", plan_text, re.MULTILINE):
            errors.append(f"PLAN_NOT_MARKED_DONE: {sn} lacks ✅ in {plan_p.name}")

    if not sbs_p.is_file():
        errors.append(f"MISSING_SBS: {sbs_p.name}")
    else:
        sbs_text = sbs_p.read_text(encoding="utf-8")
        if re.search(rf"^##[ \t]+{sn_re}(?!\.\d)(?:[ \t]+—|$)", sbs_text, re.MULTILINE):
            errors.append(f"SBS_STILL_CONTAINS_STEP: remove {sn} from {sbs_p.name}")

    if errors:
        for e in errors:
            print(f"CLOSE_FAIL: {e}", file=sys.stderr)
        return 1

    print(f"CLOSE_OK: {slug} {sn} logged with Run by and output evidence, marked ✅ in plan, and removed from SBS.")
    return 0


def _main_with_offer() -> int:
    rc = main()
    if rc == 0:
        try:
            from lib.guidance import offer_after_script
            offer_after_script("close-project")  # guided, terminal only, stderr only (spec §4)
        except Exception:
            pass
    return rc


if __name__ == "__main__":
    raise SystemExit(_main_with_offer())
