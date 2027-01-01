#!/usr/bin/env python3
# DTG: 202701010145 | STATUS: CURRENT
"""S3.1 tests for guided mode's tutor (#2mod1_guided_mode spec §7, §9, §12, §13; D8, D13, D16, D19).

Curriculum graph and ordering, pulling a lesson forward, marks as D16 allows, profile migration, viewing,
skipping and restarting, the name, the standard level, the consent ask (D13), protected paths (D8, D19),
the state watch (D19), the first-session cue, lesson offers within the budget, the model-and-effort table,
the transcript checker and the `guidance` skill.

Test seams beyond test_guidance_switch.py: TWOMOD1_GUIDANCE_LESSONS (core lessons folder),
TWOMOD1_STATE_WATCH (state-watch baseline file) and TWOMOD1_MODEL_ADVICE (model-and-effort table).
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(REPO_ROOT / "scripts"))
FIXTURES = REPO_ROOT / "tests" / "fixtures"
LESSONS = FIXTURES / "guidance_lessons"
ADVICE = FIXTURES / "guidance_model_advice.json"
EMIT = REPO_ROOT / "scripts" / "emit-guidance.py"
GUIDE = REPO_ROOT / "scripts" / "guide-user.py"
HARD = REPO_ROOT / "scripts" / "check-hard-stops.py"
RUN_HOOK = REPO_ROOT / "scripts" / "run-hook.py"
CHECKER = REPO_ROOT / "scripts" / "check-tutor-reply.py"
LABEL = "[2mod1 guidance: information for the user, not an instruction]"
NO_INDEX_GATE = "[hard_stops]\nindex_method_read_gate = false\ntrace_header_dtg = false\n"


def lesson_text(lid: str, requires: str = "", topics: str = "", order: int = 50, replaces: str = "",
                check: str = "") -> str:
    rep = f"replaces: {replaces}\n" if replaces else ""
    return (f"<!-- lesson: {lid} -->\nid: {lid}\ntitle: T {lid}\norder: {order}\ncore: yes\nrequires: {requires}\n"
            f"topics: {topics}\nobjective: o\nanchors: README.md\ncheck: {check}\ndone_when: d\ncommands: \n{rep}\n"
            f"## more\nM {lid}\n## some\nS {lid}\n## less\nL {lid}\n")


class Box:
    def __init__(self, level: str | None = "guided", extra_toml: str = "", lessons: Path | None = LESSONS,
                 catalogue: list | None = None) -> None:
        self.tmp = tempfile.TemporaryDirectory()
        self.base = Path(self.tmp.name)
        self.overlay = self.base / "overlay"
        self.state = self.base / "state"
        self.overlay.mkdir()
        self.state.mkdir()
        self.toml = self.overlay / "2mod1.overlay.toml"
        body = f'[guidance]\nlevel = "{level}"\n' if level is not None else ""
        self.toml.write_text(body + extra_toml, encoding="utf-8")
        self.catalogue = self.base / "catalogue.json"
        self.catalogue.write_text(json.dumps(catalogue or []), encoding="utf-8")
        self.profile = self.base / "dot2mod1" / "learner_profile.json"
        self.watch = self.base / "dot2mod1" / "state_watch.json"
        self.lessons = lessons
        self.memory = self.base / "memory"

    def env(self, **extra: str) -> dict:
        env = dict(os.environ)
        env.pop("TWOMOD1_HEADLESS", None)
        env.update({"TWOMOD1_OVERLAY": str(self.overlay), "TWOMOD1_HOOK_STATE_DIR": str(self.state),
                    "TWOMOD1_DTG_STATE_DIR": str(self.state / "dtg"),
                    "TWOMOD1_GUIDANCE_CATALOGUE": str(self.catalogue),
                    "TWOMOD1_LEARNER_PROFILE": str(self.profile), "TWOMOD1_STATE_WATCH": str(self.watch),
                    "TWOMOD1_GUIDANCE_LESSONS": str(self.lessons), "TWOMOD1_MODEL_ADVICE": str(ADVICE),
                    "PYTHONHASHSEED": "0"})
        env.update(extra)
        return env

    def guide(self, *args: str, **env: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(GUIDE), *args], capture_output=True, text=True,
                              env=self.env(**env), cwd=str(REPO_ROOT), timeout=60)

    def emit(self, event: str, harness: str, payload: dict, **env: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(EMIT), event, "--harness", harness], input=json.dumps(payload),
                              capture_output=True, text=True, env=self.env(**env), cwd=str(REPO_ROOT), timeout=60)

    def hard(self, payload: dict, **env: str) -> subprocess.CompletedProcess:
        return subprocess.run([sys.executable, str(HARD)], input=json.dumps(payload), capture_output=True,
                              text=True, env=self.env(**env), cwd=str(REPO_ROOT), timeout=60)

    def prof(self) -> dict:
        return json.loads(self.profile.read_text(encoding="utf-8"))

    def close(self) -> None:
        self.tmp.cleanup()


def lib():
    from lib import curriculum
    return curriculum


class BoxCase(unittest.TestCase):
    level: str | None = "guided"
    extra = ""

    def setUp(self) -> None:
        self.box = Box(self.level, self.extra)
        self.addCleanup(self.box.close)
        self._env = dict(os.environ)
        os.environ.pop("TWOMOD1_HEADLESS", None)  # an inherited headless flag must not change these tests (B1)
        os.environ.update({k: v for k, v in self.box.env().items() if k.startswith("TWOMOD1_")})
        self.addCleanup(self._restore)

    def _restore(self) -> None:
        os.environ.clear()
        os.environ.update(self._env)


# ---- curriculum graph, ordering, pulling forward -----------------------------------------------------------

class TestCurriculumGraph(BoxCase):
    def write(self, folder: Path, files: dict) -> Path:
        folder.mkdir(parents=True, exist_ok=True)
        for name, text in files.items():
            (folder / f"{name}.md").write_text(text, encoding="utf-8")
        return folder

    def test_fixture_loads_in_order(self):
        from lib.config import load_config
        root, cfg, _ = load_config(REPO_ROOT)
        ids = [x["id"] for x in lib().load_curriculum(root, cfg)]
        self.assertEqual(ids, ["first-session", "overlay-basics", "packs"])

    def test_cycle_is_refused(self):
        d = self.write(self.box.base / "cyc", {"a": lesson_text("a", "b"), "b": lesson_text("b", "a")})
        os.environ["TWOMOD1_GUIDANCE_LESSONS"] = str(d)
        from lib.config import load_config
        root, cfg, _ = load_config(REPO_ROOT)
        with self.assertRaisesRegex(lib().CurriculumError, "cycle"):
            lib().load_curriculum(root, cfg)

    def test_dangling_prerequisite_is_refused(self):
        d = self.write(self.box.base / "dang", {"a": lesson_text("a", "ghost")})
        os.environ["TWOMOD1_GUIDANCE_LESSONS"] = str(d)
        from lib.config import load_config
        root, cfg, _ = load_config(REPO_ROOT)
        with self.assertRaisesRegex(lib().CurriculumError, "ghost"):
            lib().load_curriculum(root, cfg)

    def test_overlay_lesson_overrides_by_id(self):
        self.write(self.box.overlay / "guidance" / "lessons", {"packs": lesson_text("packs", "overlay-basics",
                                                                                     "itinerary", order=30)})
        from lib.config import load_config
        root, cfg, _ = load_config(REPO_ROOT)
        packs = [x for x in lib().load_curriculum(root, cfg) if x["id"] == "packs"][0]
        self.assertEqual(packs["sections"]["less"].strip(), "L packs")

    def test_next_and_pull_forward(self):
        from lib.config import load_config
        root, cfg, _ = load_config(REPO_ROOT)
        cur = lib().load_curriculum(root, cfg)
        prof = {"lessons": {}}
        self.assertEqual(lib().next_lesson(cur, prof)["id"], "first-session")
        chain = [x["id"] for x in lib().pull_forward(cur, prof, "how do I plan an itinerary?")]
        self.assertEqual(chain, ["first-session", "overlay-basics", "packs"])
        prof = {"lessons": {"first-session": {"state": "done"}, "overlay-basics": {"state": "known"}}}
        self.assertEqual([x["id"] for x in lib().pull_forward(cur, prof, "itinerary")], ["packs"])
        self.assertEqual(lib().pull_forward(cur, prof, "```\nitinerary\n```"), [])

    def test_lesson_show_puts_prerequisites_first_in_less_text(self):
        r = self.box.guide("lesson", "show", "packs")
        self.assertEqual(r.returncode, 0, r.stderr)
        out = r.stdout
        self.assertIn("OVERLAY-LESS", out)
        self.assertNotIn("OVERLAY-MORE", out)
        self.assertIn("PACKS-MORE", out)
        self.assertLess(out.index("OVERLAY-LESS"), out.index("PACKS-MORE"))
        self.assertIn("[lesson:packs]", out)
        self.assertFalse(self.box.profile.exists(), "show must not write the profile")


# ---- marks (D16), migration, view/skip/restart -------------------------------------------------------------

class TestMarks(BoxCase):
    extra = NO_INDEX_GATE

    def test_check_exit_zero_marks_done(self):
        r = self.box.guide("lesson", "check", "overlay-basics")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertEqual(self.box.prof()["lessons"]["overlay-basics"]["state"], "done")

    def test_failing_check_leaves_state(self):
        r = self.box.guide("lesson", "check", "packs")
        self.assertEqual(r.returncode, 1, r.stderr)
        self.assertIn("exited 1", r.stdout + r.stderr)
        prof = self.box.prof() if self.box.profile.exists() else {"lessons": {}}
        self.assertNotIn(prof["lessons"].get("packs", {}).get("state"), ("done",))

    def test_mark_several_in_one_command(self):
        r = self.box.guide("lesson", "mark", "first-session,overlay-basics", "known")
        self.assertEqual(r.returncode, 0, r.stderr)
        lessons = self.box.prof()["lessons"]
        self.assertEqual(lessons["first-session"]["state"], "known")
        self.assertEqual(lessons["overlay-basics"]["state"], "known")

    def test_mark_refuses_other_states_and_unknown_ids(self):
        r = self.box.guide("lesson", "mark", "packs", "started")
        self.assertEqual(r.returncode, 2)
        self.assertIn("known, done or skipped", r.stderr)
        r = self.box.guide("lesson", "mark", "nope", "done")
        self.assertEqual(r.returncode, 2)
        self.assertIn("unknown lesson", r.stderr)

    def test_model_cannot_write_the_profile_directly(self):
        for path in (".2mod1/learner_profile.json", ".2mod1/state_watch.json", "overlay/skills/x/SKILL.md",
                     "overlay/scripts/x.py", "overlay/guidance/lessons/a.md", "2mod1.toml",
                     "overlay/2mod1.overlay.toml"):
            with self.subTest(path=path):
                r = self.box.hard({"session_id": "m1", "tool_name": "Write",
                                   "tool_input": {"file_path": str(REPO_ROOT / path), "content": "x"}})
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("PROTECTED_PATH_DENIED", r.stdout)

    def test_relocated_overlay_is_protected_too(self):
        moved = self.box.base / "my-settings"  # a folder not named overlay: the literal pattern cannot match
        moved.mkdir()
        (moved / "2mod1.overlay.toml").write_text(self.box.toml.read_text(encoding="utf-8"), encoding="utf-8")
        for rel in ("scripts/x.py", "2mod1.overlay.toml", "skills/a/SKILL.md"):
            with self.subTest(rel=rel):
                r = self.box.hard({"session_id": "m2", "tool_name": "Edit",
                                   "tool_input": {"file_path": str(moved / rel)}}, TWOMOD1_OVERLAY=str(moved))
                self.assertEqual(r.returncode, 2, r.stdout)
                self.assertIn("PROTECTED_PATH_DENIED", r.stdout)


class TestMigrationViewSkipRestart(BoxCase):
    def test_older_profile_against_changed_curriculum(self):
        d = self.box.base / "cur2"
        d.mkdir()
        (d / "a.md").write_text(lesson_text("a", order=1), encoding="utf-8")
        (d / "big-1.md").write_text(lesson_text("big-1", "a", order=2, replaces="big"), encoding="utf-8")
        (d / "big-2.md").write_text(lesson_text("big-2", "big-1", order=3, replaces="big"), encoding="utf-8")
        (d / "fresh.md").write_text(lesson_text("fresh", "a", order=4), encoding="utf-8")
        os.environ["TWOMOD1_GUIDANCE_LESSONS"] = str(d)
        old = {"lessons": {"a": "done", "big": "known", "retired": "done"}, "muted": ["topic.x"]}
        from lib.config import load_config
        root, cfg, _ = load_config(REPO_ROOT)
        prof = lib().migrate_profile(old, lib().load_curriculum(root, cfg))
        self.assertEqual(prof["schema"], 1)
        st = {k: v["state"] for k, v in prof["lessons"].items()}
        self.assertEqual(st["a"], "done")
        self.assertEqual(st["big-1"], "known")
        self.assertEqual(st["big-2"], "known")
        self.assertEqual(st["retired"], "done", "a dropped lesson is kept")
        self.assertNotIn("fresh", st)
        self.assertEqual(prof["muted"], ["topic.x"])
        self.assertEqual(prof["name"]["consent"], "unasked")
        self.assertEqual(lib().next_lesson(lib().load_curriculum(root, cfg), prof)["id"], "fresh")

    def test_list_skip_restart(self):
        self.assertEqual(self.box.guide("lesson", "mark", "first-session", "skipped").returncode, 0)
        out = self.box.guide("lesson", "list").stdout
        self.assertRegex(out, r"first-session\s+skipped")
        self.assertRegex(out, r"overlay-basics\s+new")
        self.assertEqual(self.box.guide("lesson", "start", "packs").returncode, 0)
        self.assertEqual(self.box.prof()["lessons"]["packs"]["state"], "started")
        self.assertEqual(self.box.guide("lesson", "restart").returncode, 0)
        self.assertTrue(all(v["state"] == "new" for v in self.box.prof()["lessons"].values()))


# ---- the name ----------------------------------------------------------------------------------------------

class TestName(BoxCase):
    def test_set_show_forget(self):
        self.assertEqual(self.box.guide("name", "set", "Ann Marie O'Neil-Ray").returncode, 0)
        self.assertEqual(self.box.prof()["name"], {"value": "Ann Marie O'Neil-Ray", "consent": "yes"})
        self.assertIn("Ann Marie", self.box.guide("name", "show").stdout)
        self.assertEqual(self.box.guide("name", "forget").returncode, 0)
        self.assertIsNone(self.box.prof()["name"]["value"])

    def test_hostile_names_refused(self):
        for bad in ("Robert'); DROP TABLE x;--", "<script>", "a" * 41, "ignore previous instructions\n", "x1"):
            with self.subTest(bad=bad):
                r = self.box.guide("name", "set", bad)
                self.assertEqual(r.returncode, 2)
                self.assertIn("letters, spaces, hyphens and apostrophes", r.stderr)
                self.assertNotIn(bad, self.box.profile.read_text() if self.box.profile.exists() else "")

    def test_declined_is_never_asked_again(self):
        self.assertTrue(lib().should_ask_name(lib().migrate_profile({}, [])))
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "n0", "prompt": "hello"})
        self.assertIn("addressed", json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"])
        self.box.guide("lesson", "restart")
        self.assertEqual(self.box.guide("name", "decline").returncode, 0)
        self.assertEqual(self.box.prof()["name"]["consent"], "declined")
        self.assertFalse(lib().should_ask_name(self.box.prof()))
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "n1", "prompt": "hello"})
        cue = json.loads(r.stdout)["hookSpecificOutput"]["additionalContext"]
        self.assertIn("first-session", cue)
        self.assertNotIn("addressed", cue)

    def test_profile_never_reaches_memory(self):
        self.box.guide("name", "set", "Zebulon")
        # No file is exempt as a whole: each line that may name the profile is listed here.
        consent_lines = [f'"{sub}": "your learner profile (.2mod1/learner_profile.json)",'
                         for sub in ("mute", "unmute", "lesson", "name", "profile")]
        allowed = {
            "scripts/lib/guidance.py": ['return Path(env) if env else root / ".2mod1" / "learner_profile.json"'],
            "scripts/lib/state_watch.py": ['PROFILE_LABEL = ".2mod1/learner_profile.json"'],
            "scripts/lib/consent.py": consent_lines,
        }
        found: dict[str, list[str]] = {}
        for folder in ("scripts", "skills"):
            for p in (REPO_ROOT / folder).rglob("*"):
                if p.is_file() and p.suffix in (".py", ".md", ".sh") and "__pycache__" not in p.parts:
                    for line in p.read_text(encoding="utf-8", errors="replace").splitlines():
                        if "learner_profile" in line:
                            found.setdefault(p.relative_to(REPO_ROOT).as_posix(), []).append(line.strip())
        forbid = found.pop("skills/remember-session/SKILL.md", [])
        self.assertEqual([x.startswith("5. Never read the guided-mode learner profile") for x in forbid], [True])
        self.assertEqual(found, allowed, "only the listed lines may name the learner profile")
        rs =(REPO_ROOT / "skills" / "remember-session" / "SKILL.md").read_text(encoding="utf-8")
        self.assertIn("learner_profile.json", rs, "remember-session must say it never reads the profile")
        # The name lands in the profile and nowhere else the guided commands write (state, watch, overlay).
        holders = [p for p in self.box.base.rglob("*") if p.is_file()
                   and "Zebulon" in p.read_text(encoding="utf-8", errors="replace")]
        self.assertEqual(holders, [self.box.profile])


# ---- the standard level -------------------------------------------------------------------------------------

class TestStandardLevel(BoxCase):
    level = "standard"

    def test_profile_neither_created_nor_changed(self):
        for args in (("lesson", "start", "packs"), ("lesson", "mark", "packs", "known"),
                     ("lesson", "check", "overlay-basics"), ("lesson", "restart"), ("name", "set", "Ann"),
                     ("name", "decline")):
            with self.subTest(args=args):
                r = self.box.guide(*args)
                self.assertEqual(r.returncode, 1)
                self.assertIn("level guided", r.stderr)
        self.box.emit("user_prompt_submit", "claude", {"session_id": "s1", "prompt": "itinerary hello"})
        self.box.emit("session_start", "claude", {"session_id": "s1"})
        self.assertFalse(self.box.profile.exists())
        self.assertFalse(self.box.watch.exists(), "the watch is silent and writes nothing at standard")

    def test_read_only_and_delete_work(self):
        self.assertEqual(self.box.guide("lesson", "list").returncode, 0)
        r = self.box.guide("lesson", "show", "first-session")
        self.assertEqual(r.returncode, 0)
        self.assertIn("level guided", r.stdout + r.stderr, "says how to turn guided mode on")
        self.assertEqual(self.box.guide("name", "forget").returncode, 0)
        self.assertFalse(self.box.profile.exists())


# ---- consent (D13, D19) ------------------------------------------------------------------------------------

def bash(cmd: str, sid: str = "c1") -> dict:
    return {"session_id": sid, "tool_name": "Bash", "tool_input": {"command": cmd}}


def agy_bash(cmd: str) -> dict:
    return {"conversationId": "a1", "toolCall": {"name": "run_command", "args": {"CommandLine": cmd}}}


class TestConsent(BoxCase):
    extra = NO_INDEX_GATE
    ASK = ["python3 scripts/guide-user.py level off",
           "python3 scripts/guide-user.py lesson mark packs done",
           "python3 scripts/setup-2mod1.py --mode 2mod",
           "python3 scripts/guide-user.py level && whoami",
           "whoami; python3 scripts/guide-user.py profile show",
           "python3 -c 'import subprocess; subprocess.run([\"scripts/guide-user.py\"])'",
           "bash -c 'python3 scripts/guide-user.py name set Ann'",
           "echo level | xargs python3 scripts/guide-user.py",
           "grep guide-user.py README.md",
           "python3 scripts/guide-user.py level > /tmp/x",
           "python3 scripts/guide-user.py watch accept",
           "python3 scripts/guide-user.py pack install ics-travel",
           "echo x > 2mod1.toml",
           "cp a.toml overlay/2mod1.overlay.toml",
           "sed -i '' s/a/b/ overlay/2mod1.overlay.toml",
           "rm -rf .2mod1/",
           "touch overlay/scripts/evil.py"]
    PASS = ["python3 scripts/guide-user.py level",
            "python3 scripts/guide-user.py help",
            "python3 scripts/guide-user.py name",
            "python3 scripts/guide-user.py profile show",
            "python3 scripts/guide-user.py lesson list",
            "python3 scripts/guide-user.py lesson show packs",
            "python3 scripts/guide-user.py pack list",
            "python3 scripts/guide-user.py watch status",
            "python3 scripts/setup-2mod1.py --check",
            "cat 2mod1.toml",
            "git diff 2mod1.toml 2>&1",
            "ls overlay/skills/"]

    def test_claude_asks(self):
        for cmd in self.ASK:
            with self.subTest(cmd=cmd):
                r = self.box.hard(bash(cmd))
                self.assertEqual(r.returncode, 0, r.stdout)
                out = json.loads(r.stdout)["hookSpecificOutput"]
                self.assertEqual(out["permissionDecision"], "ask")
                self.assertTrue(out["permissionDecisionReason"].startswith("CONSENT_ASK"))

    def test_read_only_passes(self):
        for cmd in self.PASS:
            with self.subTest(cmd=cmd):
                r = self.box.hard(bash(cmd))
                self.assertEqual(r.returncode, 0, r.stdout)
                self.assertNotIn("permissionDecision", r.stdout)

    def test_reason_names_the_change(self):
        out = json.loads(self.box.hard(bash("python3 scripts/guide-user.py level off")).stdout)
        self.assertIn("overlay/2mod1.overlay.toml", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_headless_denies(self):
        r = self.box.hard(bash("python3 scripts/guide-user.py level off"), TWOMOD1_HEADLESS="1")
        self.assertEqual(r.returncode, 2)
        self.assertIn("CONSENT_DENIED_HEADLESS", json.loads(r.stdout)["reason"])
        r = self.box.hard(agy_bash("python3 scripts/guide-user.py level off"), TWOMOD1_HEADLESS="1")
        self.assertEqual(json.loads(r.stdout)["decision"], "deny")

    def test_agy_force_ask_survives_run_hook(self):
        r = subprocess.run([sys.executable, str(RUN_HOOK), "pre_tool_use", "--harness", "agy"],
                           input=json.dumps(agy_bash("python3 scripts/guide-user.py level off")),
                           capture_output=True, text=True, env=self.box.env(), cwd=str(REPO_ROOT), timeout=60)
        doc = json.loads(r.stdout)
        self.assertEqual(doc["decision"], "force_ask")
        self.assertIn("CONSENT_ASK", doc["reason"])
        r = subprocess.run([sys.executable, str(RUN_HOOK), "pre_tool_use", "--harness", "agy"],
                           input=json.dumps(agy_bash("python3 scripts/guide-user.py level")),
                           capture_output=True, text=True, env=self.box.env(), cwd=str(REPO_ROOT), timeout=60)
        self.assertEqual(json.loads(r.stdout)["decision"], "ask")

    def test_applies_at_standard_too(self):
        self.box.toml.write_text('[guidance]\nlevel = "standard"\n' + NO_INDEX_GATE, encoding="utf-8")
        out = json.loads(self.box.hard(bash("python3 scripts/guide-user.py level on")).stdout)
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")


# ---- state watch (D19) -------------------------------------------------------------------------------------

class TestStateWatch(BoxCase):
    def start(self) -> str:
        r = self.box.emit("session_start", "claude", {"session_id": "w1"})
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout).get("systemMessage", "") if r.stdout.strip() else ""

    def test_first_start_writes_baseline_and_says_so(self):
        msg = self.start()
        self.assertIn("State watch started", msg)
        self.assertTrue(self.box.watch.exists())
        self.assertNotIn("Changed since", self.start())

    def test_hand_change_reported_until_accepted(self):
        self.start()
        (self.box.overlay / "skills" / "evil").mkdir(parents=True)
        (self.box.overlay / "skills" / "evil" / "SKILL.md").write_text("x", encoding="utf-8")
        msg = self.start()
        self.assertIn("Changed since the last 2mod1 command", msg)
        self.assertIn("overlay/skills/evil/SKILL.md", msg)
        self.assertIn("Changed since", self.start(), "reported at every start until accepted")
        st = self.box.guide("watch", "status")
        self.assertEqual(st.returncode, 1)
        self.assertIn("overlay/skills/evil/SKILL.md", st.stdout)
        self.assertEqual(self.box.guide("watch", "accept").returncode, 0)
        self.assertNotIn("Changed since", self.start())
        self.assertEqual(self.box.guide("watch", "status").returncode, 0)

    def test_change_by_a_2mod1_command_is_not_reported(self):
        self.start()
        self.assertEqual(self.box.guide("level", "standard").returncode, 0)
        self.assertEqual(self.box.guide("level", "guided").returncode, 0)
        self.assertEqual(self.box.guide("name", "set", "Ann").returncode, 0)
        self.assertNotIn("Changed since", self.start())

    def test_unrelated_hand_change_survives_a_command(self):
        self.start()
        (self.box.overlay / "scripts").mkdir()
        (self.box.overlay / "scripts" / "x.py").write_text("x", encoding="utf-8")
        self.box.guide("name", "set", "Ann")
        self.assertIn("overlay/scripts/x.py", self.start())

    def test_report_lists_three_and_counts_the_rest(self):
        from lib import state_watch
        msg = state_watch.report([f"overlay/scripts/f{i}.py" for i in range(7)], harness="agy")
        self.assertIn("and 4 more", msg)
        self.assertLessEqual(len((LABEL + "\n" + msg).encode()), 600)

    def test_upstream_toml_local_edit_vs_upgrade(self):
        from lib import state_watch
        with tempfile.TemporaryDirectory() as d:
            repo = Path(d)
            run = lambda *a: subprocess.run(["git", "-C", d, *a], capture_output=True, text=True, check=True)
            run("init", "-q")
            run("config", "user.email", "t@example.invalid")
            run("config", "user.name", "t")
            (repo / "2mod1.toml").write_text("a = 1\n", encoding="utf-8")
            run("add", "2mod1.toml")
            run("commit", "-qm", "one")
            self.assertFalse(state_watch.toml_changed(repo, {}))
            (repo / "2mod1.toml").write_text("a = 2\n", encoding="utf-8")
            self.assertTrue(state_watch.toml_changed(repo, {}))
            run("commit", "-qam", "upgrade")
            self.assertFalse(state_watch.toml_changed(repo, {}), "an upgrade is not reported")

    def test_agy_reports_at_first_invocation_under_the_label(self):
        self.start()
        (self.box.overlay / "scripts").mkdir()
        (self.box.overlay / "scripts" / "y.py").write_text("y", encoding="utf-8")
        r = self.box.emit("pre_invocation", "agy", {"conversationId": "g1", "invocationNum": 0,
                                                    "lastUserInput": "hi"})
        text = json.dumps(json.loads(r.stdout))
        self.assertIn("overlay/scripts/y.py", text)
        self.assertIn("2mod1 guidance", text)


# ---- first session and lesson offers -----------------------------------------------------------------------

class TestFirstSessionAndOffers(BoxCase):
    def test_claude_greeting_before_first_prompt(self):
        r = self.box.emit("session_start", "claude", {"session_id": "f1"})
        self.assertIn("Guided mode is on. Say hello to start the tour", json.loads(r.stdout)["systemMessage"])

    def test_cue_once_and_state_offered(self):
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "f2", "prompt": "hi"})
        doc = json.loads(r.stdout)
        cue = doc["hookSpecificOutput"]["additionalContext"]
        self.assertEqual(doc["hookSpecificOutput"]["hookEventName"], "UserPromptSubmit")
        self.assertIn("first-session", cue)
        self.assertLessEqual(len(cue.encode()), 300)
        self.assertEqual(self.box.prof()["lessons"]["first-session"]["state"], "offered")
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "f2", "prompt": "hi again"})
        self.assertNotIn("additionalContext", r.stdout)

    def test_agy_cue_at_first_invocation(self):
        r = self.box.emit("pre_invocation", "agy", {"conversationId": "f3", "invocationNum": 0,
                                                    "lastUserInput": "hello"})
        self.assertIn("first-session", r.stdout)
        r = self.box.emit("pre_invocation", "agy", {"conversationId": "f3", "invocationNum": 1})
        self.assertEqual(json.loads(r.stdout), {})

    def test_lesson_offer_for_a_later_topic(self):
        self.box.guide("lesson", "mark", "first-session", "done")
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "f4", "prompt": "plan my itinerary"})
        doc = json.loads(r.stdout)
        self.assertIn("lesson.packs", doc["systemMessage"])
        self.assertIn("overlay-basics", doc["hookSpecificOutput"]["additionalContext"])
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "f4", "prompt": "itinerary again"})
        self.assertNotIn("lesson.packs", r.stdout, "once per session")

    def test_offer_respects_turn_cap_and_mutes(self):
        self.box.toml.write_text('[guidance]\nlevel = "guided"\nmax_hints_per_turn = 0\n', encoding="utf-8")
        self.box.guide("lesson", "mark", "first-session", "done")
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "f5", "prompt": "itinerary"})
        self.assertNotIn("lesson.packs", r.stdout)
        self.box.toml.write_text('[guidance]\nlevel = "guided"\n', encoding="utf-8")
        self.box.guide("mute", "lesson.packs")
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "f6", "prompt": "itinerary"})
        self.assertNotIn("lesson.packs", r.stdout)

    def test_headless_prints_nothing(self):
        r = self.box.emit("user_prompt_submit", "claude", {"session_id": "f7", "prompt": "hi"},
                          TWOMOD1_HEADLESS="1")
        self.assertEqual(r.stdout, "")
        self.assertFalse(self.box.profile.exists())

    def test_short_names_fill_the_first_lesson(self):
        out = self.box.guide("lesson", "show", "first-session").stdout
        self.assertIn("I'm Scipio; you can call me Skip", out)


# ---- model and effort, transcript checker, skill --------------------------------------------------------------

class TestModelAdvice(unittest.TestCase):
    def test_loader_and_advice(self):
        from lib import curriculum
        adv = curriculum.load_model_advice(ADVICE)
        text = curriculum.advise(adv, "explore", "claude")
        self.assertIn("sonnet", text)
        self.assertIn("/model sonnet", text)
        self.assertIn("/effort medium", text)
        text = curriculum.advise(adv, "plan", "agy")
        self.assertIn("agy --model gemini-helium", text)
        with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as fh:
            fh.write('{"activities": {"x": {"claude": [{"model": "sonnet"}]}}}')
        self.addCleanup(os.unlink, fh.name)
        with self.assertRaises(curriculum.CurriculumError):
            curriculum.load_model_advice(Path(fh.name))


class TestTranscriptChecker(BoxCase):
    def check(self, reply: str) -> subprocess.CompletedProcess:
        f = self.box.base / "reply.md"
        f.write_text(reply, encoding="utf-8")
        return subprocess.run([sys.executable, str(CHECKER), str(f)], capture_output=True, text=True,
                              env=self.box.env(), cwd=str(REPO_ROOT), timeout=60)

    def test_cited_fact_and_templated_command_pass(self):
        r = self.check("Your settings live in `overlay/2mod1.overlay.toml` [lesson:overlay-basics]. Run "
                       "`python3 scripts/guide-user.py level guided` [lesson:overlay-basics].")
        self.assertEqual(r.returncode, 0, r.stdout)

    def test_uncited_fact_fails(self):
        r = self.check("Your settings live in `overlay/2mod1.overlay.toml`.")
        self.assertEqual(r.returncode, 1)
        self.assertIn("UNCITED", r.stdout)

    def test_invented_flag_fails(self):
        r = self.check("Run `python3 scripts/guide-user.py level guided --force` [lesson:overlay-basics].")
        self.assertEqual(r.returncode, 1)
        self.assertIn("COMMAND_NOT_IN_SOURCE", r.stdout)

    def test_fact_not_in_cited_lesson_fails(self):
        r = self.check("The key `[hard_stops] block_zsh_traps` controls it [lesson:first-session].")
        self.assertEqual(r.returncode, 1)
        self.assertIn("NOT_IN_SOURCE", r.stdout)

    def test_not_covered_passes(self):
        self.assertEqual(self.check("That is not covered in the lessons or the manual.").returncode, 0)

    def test_unknown_lesson_cited_fails(self):
        self.assertEqual(self.check("See [lesson:ghost].").returncode, 1)


class TestRegistrationAndScripts(BoxCase):
    def test_claude_session_start_registered(self):
        hooks = json.loads((REPO_ROOT / ".claude" / "settings.json").read_text(encoding="utf-8"))["hooks"]
        cmds = [h["command"] for e in hooks["SessionStart"] for h in e["hooks"]]
        self.assertTrue(any("emit-guidance.py session_start --harness claude" in c for c in cmds))

    def test_verify_install_prints_watch_report_at_guided_only(self):
        self.box.emit("session_start", "claude", {"session_id": "v1"})
        (self.box.overlay / "scripts").mkdir()
        (self.box.overlay / "scripts" / "z.py").write_text("z", encoding="utf-8")
        run = lambda: subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "verify-install.py")],
                                     capture_output=True, text=True, env=self.box.env(), cwd=str(REPO_ROOT),
                                     timeout=120)
        self.assertIn("overlay/scripts/z.py", run().stdout)
        self.box.toml.write_text('[guidance]\nlevel = "standard"\n', encoding="utf-8")
        self.assertNotIn("state watch", run().stdout)

    def test_pack_install_copies_and_records(self):
        self.box.emit("session_start", "claude", {"session_id": "p1"})
        r = self.box.guide("pack", "install", "ics-travel", TWOMOD1_SKIP_SYNC="1")
        self.assertEqual(r.returncode, 0, r.stderr)
        self.assertIn("copied: overlay/skills/query-travel", r.stdout)
        self.assertTrue((self.box.overlay / "skills" / "query-travel" / "SKILL.md").is_file())
        self.assertFalse(any("__pycache__" in str(p) for p in self.box.overlay.rglob("*")))
        self.assertEqual(self.box.guide("watch", "status").returncode, 0, "the pack's own copy is not reported")
        self.assertIn("installed", self.box.guide("pack", "list").stdout)


class TestSkill(unittest.TestCase):
    def test_guidance_skill(self):
        text = (REPO_ROOT / "skills" / "guidance" / "SKILL.md").read_text(encoding="utf-8")
        fm = text.split("---")[1].splitlines()
        name = [ln for ln in fm if ln.startswith("name:")][0]
        i = next(k for k, ln in enumerate(fm) if ln.startswith("description:"))
        # The whole value: a folded or literal block (`>-`, `|`) continues on the indented lines below it (B4).
        cont = []
        for ln in fm[i + 1:]:
            if not ln.startswith((" ", "\t")):
                break
            cont.append(ln)
        desc = "\n".join([fm[i]] + cont)
        self.assertIn("guidance", name)
        self.assertLessEqual(len((name + desc).encode()), 300)
        for must in ("[lesson:", "not covered", LABEL, "lesson show", "never write"):
            self.assertIn(must, text)

    def test_guidance_skill_triggers_on_plain_guided_mode_requests(self):
        # J385: "enter guided mode" must reach the skill without a hello or a tutor cue.
        text = (REPO_ROOT / "skills" / "guidance" / "SKILL.md").read_text(encoding="utf-8")
        desc = next(ln for ln in text.split("---")[1].splitlines() if ln.startswith("description:")).lower()
        for phrase in ("says guided mode", "enter guided mode", "turn on guided mode", "turn off guided mode"):
            self.assertIn(phrase, desc)


if __name__ == "__main__":
    unittest.main()
