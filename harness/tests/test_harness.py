"""Tests for the harness: delta parsing, check.py flow, hooks and init.py. Standard library only.

    python3 -m unittest discover -s harness/tests -v
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

HERE = Path(__file__).resolve().parent
SRC = HERE.parent
sys.path.insert(0, str(SRC / "harness"))
import hlib  # noqa: E402

PY = sys.executable
ENV = {k: v for k, v in os.environ.items() if k != "CLAUDE_PROJECT_DIR"}
ENV["PYTHONIOENCODING"] = "utf-8"


def sh(args, cwd, stdin=None):
    return subprocess.run(args, cwd=cwd, input=stdin, capture_output=True, text=True, env=ENV,
                          encoding="utf-8")


DELTA = textwrap.dedent("""\
    영역: engine

    ## ADDED
    ### R-001 엔진 실행
    게임은 실행하면 빈 장면을 그린다.
    #### S1 헤드리스 실행
    - WHEN 엔진을 실행하면
    - THEN 오류 없이 끝난다
    - 확인: `{py} -m unittest tests.test_engine`
    #### S2 창 띄우기
    - WHEN 실행하면
    - THEN 창이 뜬다
    - 확인: 사람

    ## 잠금
    - tests/test_engine.py
    """)

TEST_ENGINE = textwrap.dedent("""\
    import unittest
    class T(unittest.TestCase):
        def test_run(self):
            import engine
            self.assertEqual(engine.run(), "ok")
    """)


class Project:
    """A temporary project with the harness installed by init.py."""

    def __init__(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = Path(self.tmp.name).resolve()
        r = sh([PY, str(SRC / "init.py"), str(self.root)], cwd=self.root)
        assert r.returncode == 0, r.stdout + r.stderr
        sh(["git", "config", "user.email", "t@t"], self.root)
        sh(["git", "config", "user.name", "t"], self.root)
        sh(["git", "add", "-A"], self.root)
        sh(["git", "commit", "-qm", "init"], self.root)

    def check(self, *args):
        return sh([PY, ".claude/harness/check.py", *args], self.root)

    def hook(self, name, payload):
        payload.setdefault("cwd", str(self.root))
        return sh([PY, f".claude/harness/hooks/{name}.py"], self.root, json.dumps(payload))

    def write(self, rel, text):
        p = self.root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_text(text, encoding="utf-8")

    def make_change(self, name="엔진연동", delta=None):
        d = f"docs/changes/{name}"
        self.write(f"{d}/proposal.md", f"# {name}\n왜: 바탕\n무엇을: 엔진\n범위 밖: -\n영향: specs/engine.md · 구조 변경: 아니오\n")
        self.write(f"{d}/delta.md", (delta or DELTA).format(py=PY))
        self.write(f"{d}/tasks.md", "- [x] 0 테스트 작성\n- [ ] 1 engine.py\n")
        self.write(f"{d}/log.md", f"# log · {name}\nstatus: WIP · iter: 0/10\n")
        self.write("tests/__init__.py", "")
        self.write("tests/test_engine.py", TEST_ENGINE)

    def run_json(self):
        return json.loads((self.root / ".claude/run.json").read_text(encoding="utf-8"))

    def close(self):
        self.tmp.cleanup()


class ParseTests(unittest.TestCase):
    def test_parse_delta(self):
        d = hlib.parse_delta(DELTA.format(py="python3") + textwrap.dedent("""\

            ## MODIFIED
            ### R-005 점프 높이   기준: 3fa9c1
            점프는 2칸.
            #### S1 높이
            - 확인: `pytest -q`

            ## REMOVED
            ### R-009 더블 점프   기준: 81d2e0 · 이유: 안 씀
            """))
        self.assertEqual(d["area"], "engine")
        self.assertEqual([r["id"] for r in d["added"]], ["R-001"])
        self.assertEqual(d["added"][0]["scenarios"][0]["check"], "python3 -m unittest tests.test_engine")
        self.assertEqual(d["added"][0]["scenarios"][1]["check"], hlib.HUMAN)
        self.assertEqual(d["modified"][0]["base"], "3fa9c1")
        self.assertEqual(d["modified"][0]["block"][0], "### R-005 점프 높이")
        self.assertEqual(d["removed"][0]["title"], "더블 점프")
        self.assertEqual(d["removed"][0]["base"], "81d2e0")
        self.assertEqual(d["locks"], ["tests/test_engine.py"])

    def test_red_exempt(self):
        d = hlib.parse_delta("## 잠금\n- a.py\n- RED 면제: S3 — 기존 기능\n")
        self.assertEqual(d["locks"], ["a.py"])
        self.assertIn("S3", d["red_exempt"])

    def test_signature_strips_numbers_paths_hex(self):
        a = hlib.signature("x\nAssertionError: 3 != 4 at /tmp/a/b.py line 12 0xdeadbeef")
        b = hlib.signature("AssertionError: 7 != 9 at /home/u/c.py line 40 0xcafebabe")
        self.assertEqual(a, b)


class FlowTests(unittest.TestCase):
    def setUp(self):
        self.p = Project()

    def tearDown(self):
        self.p.close()

    def test_full_change_lifecycle(self):
        p = self.p
        p.make_change()
        r = p.check("start", "엔진연동")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("루프 시작", r.stdout)
        # still failing: engine.py missing
        r = p.check("run")
        self.assertEqual(r.returncode, 2, r.stdout)
        st = p.run_json()["scenarios"]["R-001/S1"]
        self.assertEqual((st["status"], st["count"]), ("FAIL", 1))
        r = p.check("run")
        self.assertEqual(p.run_json()["scenarios"]["R-001/S1"]["count"], 2)
        # implement
        p.write("engine.py", "def run():\n    return 'ok'\n")
        r = p.check("run")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("사람 확인 대기", r.stdout)
        log = (p.root / "docs/changes/엔진연동/log.md").read_text(encoding="utf-8")
        self.assertTrue(log.startswith("# log · 엔진연동\nstatus: WIP · iter: 3/10"), log)
        r = p.check("done", "엔진연동")
        self.assertEqual(r.returncode, 2, r.stdout)  # human check pending
        p.check("human", "R-001/S2", "ok")
        r = p.check("done", "엔진연동")
        self.assertEqual(r.returncode, 0, r.stdout)
        spec = (p.root / "docs/specs/engine.md").read_text(encoding="utf-8")
        self.assertIn("| R-001 | 엔진 실행 |", spec)
        self.assertIn("### R-001 엔진 실행", spec)
        self.assertIn("#### S2 창 띄우기", spec)
        r = p.check("archive", "엔진연동")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertFalse((p.root / ".claude/run.json").exists())
        arch = list((p.root / "docs/changes/archive").glob("*-엔진연동"))
        self.assertEqual(len(arch), 1)
        self.assertIn("status: DONE", (arch[0] / "log.md").read_text(encoding="utf-8"))
        # specs checks now run in `all`
        r = p.check("all")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("R-001/S1", r.stdout)
        self.assertEqual(p.check("next-id").stdout.strip(), "R-002")

    def test_red_check_refuses_already_passing(self):
        p = self.p
        p.make_change()
        p.write("engine.py", "def run():\n    return 'ok'\n")
        r = p.check("start", "엔진연동")
        self.assertEqual(r.returncode, 1)
        self.assertIn("RED 아님", r.stdout)

    def test_cannot_run_check_is_error(self):
        p = self.p
        p.make_change(delta=DELTA.replace("{py} -m unittest tests.test_engine", "no-such-tool-xyz"))
        r = p.check("start", "엔진연동")
        self.assertEqual(r.returncode, 1)
        self.assertIn("실행할 수 없어요", r.stdout)

    def test_second_change_in_same_folder_points_to_worktree(self):
        p = self.p
        p.make_change()
        p.check("start", "엔진연동")
        p.make_change("점프")
        r = p.check("start", "점프")
        self.assertEqual(r.returncode, 1)
        self.assertIn("check.py worktree 점프", r.stdout)

    def test_modified_base_mismatch_stops_done(self):
        p = self.p
        p.write("docs/specs/engine.md", "# engine\n\n| ID | 요구사항 | 추가된 변경 |\n|----|----|----|\n"
                "| R-001 | 엔진 실행 | x |\n\n### R-001 엔진 실행\n옛 문장.\n")
        delta = textwrap.dedent("""\
            영역: engine
            ## MODIFIED
            ### R-001 엔진 실행   기준: 000000
            새 문장.
            #### S1 실행
            - 확인: `{py} -c "pass"`
            """)
        p.make_change("수정", delta=delta)
        r = p.check("start", "수정")
        self.assertEqual(r.returncode, 0, r.stdout)  # MODIFIED is not RED-checked
        p.check("run")
        r = p.check("done", "수정")
        self.assertEqual(r.returncode, 1)
        self.assertIn("기준이 달라요", r.stdout)
        # with the right fingerprint it merges
        fp = p.check("fingerprint", "R-001").stdout.strip()
        dp = p.root / "docs/changes/수정/delta.md"
        dp.write_text(dp.read_text(encoding="utf-8").replace("000000", fp), encoding="utf-8")
        self.assertEqual(p.check("start", "수정").returncode, 1)  # delta is locked: a person must relock
        p.check("start", "수정", "--relock")
        p.check("run")
        r = p.check("done", "수정")
        self.assertEqual(r.returncode, 0, r.stdout)
        spec = (p.root / "docs/specs/engine.md").read_text(encoding="utf-8")
        self.assertIn("새 문장.", spec)
        self.assertNotIn("옛 문장.", spec)

    def test_added_id_clash_is_renumbered(self):
        p = self.p
        p.write("docs/specs/engine.md", "# engine\n\n| ID | 요구사항 | 추가된 변경 |\n|----|----|----|\n"
                "| R-001 | 다른 것 | x |\n\n### R-001 다른 것\n이미 있음.\n")
        p.make_change()
        p.check("start", "엔진연동")
        p.write("engine.py", "def run():\n    return 'ok'\n")
        p.check("run")
        p.check("human", "R-001/S2", "ok")
        r = p.check("done", "엔진연동")
        self.assertEqual(r.returncode, 0, r.stdout)
        self.assertIn("R-001 → R-002", r.stdout)
        spec = (p.root / "docs/specs/engine.md").read_text(encoding="utf-8")
        self.assertIn("### R-002 엔진 실행", spec)
        self.assertIn("### R-001 다른 것", spec)


class GateTests(unittest.TestCase):
    def setUp(self):
        self.p = Project()
        self.p.make_change()
        self.p.check("start", "엔진연동")

    def tearDown(self):
        self.p.close()

    def gate(self, sid="s1", active=False):
        r = self.p.hook("change_gate", {"session_id": sid, "stop_hook_active": active})
        return json.loads(r.stdout) if r.stdout.strip() else {}

    def test_continues_then_stops_on_same_failure_three_times(self):
        out = self.gate()
        self.assertEqual(out.get("decision"), "block")  # first turn: continue
        for i in range(3):
            self.p.check("run")
            self.p.write("docs/changes/엔진연동/log.md",
                         (self.p.root / "docs/changes/엔진연동/log.md").read_text(encoding="utf-8")
                         + f"\n## #{i + 1} · R-001/S1 · RETRY · 2026-11-28\nA: a\nO: o\nR: r\nN: n\n")
            out = self.gate()
        self.assertNotIn("decision", out)
        self.assertIn("3번", out.get("systemMessage", ""))
        self.assertEqual(self.p.run_json()["phase"], "paused")

    def test_untouched_failures_do_not_count(self):
        for _ in range(4):
            self.p.check("run", "R-001/S2")  # human scenario named; S1 untouched
        self.assertEqual(self.p.run_json()["scenarios"]["R-001/S1"]["count"], 0)
        for _ in range(2):
            self.p.check("run", "R-001/S1")
        self.assertEqual(self.p.run_json()["scenarios"]["R-001/S1"]["count"], 2)

    def test_other_session_is_ignored(self):
        self.gate("s1")
        self.assertEqual(self.gate("other"), {})

    def test_nudges_once_when_code_changed_without_log_entry(self):
        self.gate()
        self.p.check("run")
        self.p.write("engine.py", "def run():\n    return 'no'\n")
        out = self.gate(active=False)
        self.assertEqual(out.get("decision"), "block")
        self.assertIn("log.md 에 이번 바퀴 항목이 없어요", out["reason"])
        out = self.gate(active=True)
        self.assertNotIn("log.md 에 이번 바퀴 항목이 없어요", out.get("reason", ""))

    def test_lock_change_stops(self):
        self.gate()
        self.p.write("tests/test_engine.py", TEST_ENGINE + "\n# edited\n")
        out = self.gate()
        self.assertIn("잠긴 파일", out.get("systemMessage", ""))

    def test_human_pending_stops_with_message(self):
        self.gate()
        self.p.write("engine.py", "def run():\n    return 'ok'\n")
        self.p.check("run")
        log = self.p.root / "docs/changes/엔진연동/log.md"
        log.write_text(log.read_text(encoding="utf-8") + "\n## #1 · R-001/S1 · PASS · 2026-11-28\nA: a\nO: o\nR: r\nN: n\n",
                       encoding="utf-8")
        out = self.gate()
        self.assertIn("사람 확인", out.get("systemMessage", ""))

    def test_no_progress_stops(self):
        self.gate()
        out = self.gate()
        self.assertIn("달라진 게 없어", out.get("systemMessage", ""))


class GuardTests(unittest.TestCase):
    def setUp(self):
        self.p = Project()

    def tearDown(self):
        self.p.close()

    def decision(self, tool, inp):
        r = self.p.hook("guard", {"tool_name": tool, "tool_input": inp})
        return json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"] if r.stdout.strip() else "allow"

    def test_blocks_push_reset_clean(self):
        self.assertEqual(self.decision("Bash", {"command": "git push origin main"}), "deny")
        self.assertEqual(self.decision("Bash", {"command": "git reset --hard HEAD~1"}), "deny")
        self.assertEqual(self.decision("Bash", {"command": "git clean -fd"}), "deny")
        self.assertEqual(self.decision("Bash", {"command": "git status && git log"}), "allow")

    def test_blocks_specs_edit_outside_done(self):
        f = str(self.p.root / "docs/specs/engine.md")
        self.assertEqual(self.decision("Write", {"file_path": f}), "deny")
        self.assertEqual(self.decision("Edit", {"file_path": str(self.p.root / "src/a.py")}), "allow")

    def test_blocks_locked_test_while_running(self):
        self.p.make_change()
        self.p.check("start", "엔진연동")
        f = str(self.p.root / "tests/test_engine.py")
        self.assertEqual(self.decision("Edit", {"file_path": f}), "deny")


class InitTests(unittest.TestCase):
    def test_install_is_idempotent_and_keeps_user_files(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            (root / "CLAUDE.md").write_text("# 내 프로젝트\n내 규칙\n", encoding="utf-8")
            for _ in range(2):
                r = sh([PY, str(SRC / "init.py"), str(root)], cwd=root)
                self.assertEqual(r.returncode, 0, r.stdout + r.stderr)
            md = (root / "CLAUDE.md").read_text(encoding="utf-8")
            self.assertIn("내 규칙", md)
            self.assertEqual(md.count("<!-- harness:start -->"), 1)
            local = json.loads((root / ".claude/settings.local.json").read_text(encoding="utf-8"))
            self.assertEqual(len(local["hooks"]["Stop"]), 1)
            self.assertEqual(local["hooks"]["Stop"][0]["hooks"][0]["args"][-1], "change_gate.py")
            self.assertTrue((root / ".claude/skills/change-run/SKILL.md").is_file())
            self.assertTrue((root / ".claude/harness/check.py").is_file())
            self.assertFalse((root / ".claude/harness/tests").exists())
            gi = (root / ".gitignore").read_text(encoding="utf-8")
            self.assertIn(".claude/run.json", gi)

    def test_statusline_idle(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t)
            sh([PY, str(SRC / "init.py"), str(root)], cwd=root)
            r = sh([PY, ".claude/harness/hooks/statusline.py"], root,
                   json.dumps({"workspace": {"current_dir": str(root)}}))
            self.assertEqual(r.stdout.strip(), "idle")


class ParallelTests(unittest.TestCase):
    """Two changes at once: one in the main folder, one in a worktree. Both add requirements to
    the same spec area; specs are merged on the main side so they never conflict."""

    def test_two_changes_same_area(self):
        p = Project()
        try:
            p.make_change()
            p.check("start", "엔진연동")
            d2 = (DELTA.replace("tests.test_engine", "tests.test_jump")
                  .replace("tests/test_engine.py", "tests/test_jump.py").replace("R-001", "R-002"))
            p.make_change("점프", delta=d2)
            p.write("tests/test_jump.py", TEST_ENGINE.replace("engine", "jump"))
            p.write("tests/test_engine.py", TEST_ENGINE)
            p.check("start", "엔진연동")  # resume: re-lock after the rewrite above
            r = p.check("worktree", "점프")
            self.assertEqual(r.returncode, 0, r.stdout)
            wt = p.root / ".claude" / "worktrees" / "점프"

            def c(*a):
                return sh([PY, ".claude/harness/check.py", *a], wt)

            self.assertEqual(c("start", "점프").returncode, 0)
            (wt / "jump.py").write_text("def run():\n    return 'ok'\n", encoding="utf-8")
            (wt / "tests" / "__init__.py").write_text("", encoding="utf-8")
            self.assertEqual(c("run").returncode, 0)
            c("human", "R-002/S2", "ok")
            r = c("done", "점프")
            self.assertIn("finish-worktree", r.stdout)
            self.assertFalse((wt / "docs/specs/engine.md").exists())
            c("archive", "점프")
            sh(["git", "add", "-A"], wt)
            sh(["git", "commit", "-qm", "change: 점프"], wt)

            # main change finishes first and commits
            p.write("engine.py", "def run():\n    return 'ok'\n")
            p.check("run")
            p.check("human", "R-001/S2", "ok")
            self.assertEqual(p.check("done", "엔진연동").returncode, 0)
            p.check("archive", "엔진연동")
            sh(["git", "add", "-A"], p.root)
            sh(["git", "commit", "-qm", "change: 엔진연동"], p.root)

            r = c("finish-worktree", "점프")
            self.assertEqual(r.returncode, 0, r.stdout)
            spec = (p.root / "docs/specs/engine.md").read_text(encoding="utf-8")
            self.assertIn("### R-001 엔진 실행", spec)
            self.assertIn("### R-002 엔진 실행", spec)
            self.assertIn("| R-002 |", spec)
            self.assertEqual(sh(["git", "status", "--porcelain"], p.root).stdout.strip(), "")
            log = sh(["git", "log", "--oneline", "-1"], p.root).stdout
            self.assertIn("change: 점프 (R-002)", log)
        finally:
            p.close()


class ReviewFixTests(unittest.TestCase):
    """Regressions for the findings of the 2026-11-29 code review."""

    def setUp(self):
        self.p = Project()

    def tearDown(self):
        self.p.close()

    def test_agent_cannot_unlock_by_restarting(self):
        p = self.p
        p.make_change()
        p.check("start", "엔진연동")
        p.write("tests/test_engine.py", "import unittest\nclass T(unittest.TestCase):\n    def test_run(self): pass\n")
        r = p.check("start", "엔진연동")
        self.assertEqual(r.returncode, 1)
        self.assertIn("--relock", r.stdout)
        self.assertEqual(p.check("run").returncode, 1)  # run refuses too
        self.assertEqual(p.check("start", "엔진연동", "--relock").returncode, 0)

    def test_editing_harness_code_is_a_lock_change(self):
        p = self.p
        p.make_change()
        p.check("start", "엔진연동")
        f = p.root / ".claude/harness/hlib.py"
        f.write_text(f.read_text(encoding="utf-8") + "\n# weakened\n", encoding="utf-8")
        r = p.check("run")
        self.assertEqual(r.returncode, 1)
        self.assertIn(".claude/harness/hlib.py", r.stdout)

    def test_done_twice_is_refused(self):
        p = self.p
        p.make_change()
        p.check("start", "엔진연동")
        p.write("engine.py", "def run():\n    return 'ok'\n")
        p.check("run")
        p.check("human", "R-001/S2", "ok")
        self.assertEqual(p.check("done", "엔진연동").returncode, 0)
        r = p.check("done", "엔진연동")
        self.assertEqual(r.returncode, 1)
        self.assertIn("이미 반영", r.stdout)
        spec = (p.root / "docs/specs/engine.md").read_text(encoding="utf-8")
        self.assertEqual(spec.count("### R-"), 1)
        self.assertEqual(p.check("start", "엔진연동").returncode, 1)

    def test_requirement_without_scenarios_is_refused(self):
        p = self.p
        p.make_change(delta="영역: engine\n## ADDED\n### R-001 무엇\n문장.\n**S1** 시나리오\n- 확인: `true`\n")
        r = p.check("start", "엔진연동")
        self.assertEqual(r.returncode, 1)
        self.assertIn("R-001", r.stdout)

    def test_human_fail_is_asked_again(self):
        p = self.p
        p.make_change()
        p.check("start", "엔진연동")
        p.check("human", "R-001/S2", "fail", "창이 안 뜸")
        self.assertEqual(p.run_json()["scenarios"]["R-001/S2"]["status"], "FAIL")
        p.check("run")
        self.assertEqual(p.run_json()["scenarios"]["R-001/S2"]["status"], "HUMAN")

    def test_korean_paths_change_the_fingerprint(self):
        p = self.p
        p.make_change()
        a = hlib.diff_fingerprint(p.root, "엔진연동")
        tasks = p.root / "docs/changes/엔진연동/tasks.md"
        tasks.write_text(tasks.read_text(encoding="utf-8") + "- [ ] 2 더\n", encoding="utf-8")
        self.assertNotEqual(a, hlib.diff_fingerprint(p.root, "엔진연동"))
        log = p.root / "docs/changes/엔진연동/log.md"
        b = hlib.diff_fingerprint(p.root, "엔진연동")
        log.write_text(log.read_text(encoding="utf-8") + "\n## #1 · - · WIP · x\n", encoding="utf-8")
        self.assertEqual(b, hlib.diff_fingerprint(p.root, "엔진연동"))  # log.md is ignored

    def test_worktree_needs_committed_harness(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            sh(["git", "init", "-q"], root)
            sh(["git", "config", "user.email", "t@t"], root)
            sh(["git", "config", "user.name", "t"], root)
            (root / "a.txt").write_text("a", encoding="utf-8")
            sh(["git", "add", "-A"], root)
            sh(["git", "commit", "-qm", "a"], root)
            sh([PY, str(SRC / "init.py"), str(root)], root)  # not committed
            r = sh([PY, ".claude/harness/check.py", "worktree", "x"], root)
            self.assertEqual(r.returncode, 1)
            self.assertIn("커밋돼 있어야", r.stdout)


class GuardTokenTests(unittest.TestCase):
    def setUp(self):
        sys.path.insert(0, str(SRC / "harness" / "hooks"))
        import guard
        self.g = guard.git_problem

    def test_allows_normal_git(self):
        for cmd in ['git commit -m "fix push notification"', "git add src/push.py", "git stash push -m x",
                    "git status && git log --oneline", "git -C sub status", "echo git push"]:
            self.assertIsNone(self.g(cmd), cmd)

    def test_blocks_dangerous_git(self):
        for cmd in ["git push", "git -C repo push origin main", "cd x && git push -f",
                    "git reset --hard HEAD~1", "git clean --force", "git clean -xfd",
                    "GIT_DIR=x git push", "python3 .claude/harness/check.py start a --relock"]:
            self.assertIsNotNone(self.g(cmd), cmd)


class SignatureTests(unittest.TestCase):
    def test_different_unittest_failures_differ(self):
        a = ("F\n======\nFAIL: test_a (t.T.test_a)\n------\nTraceback (most recent call last):\n"
             "AssertionError: 0 != 1\n------\nRan 1 test in 0.001s\n\nFAILED (failures=1)\n")
        b = a.replace("test_a", "test_b").replace("0 != 1", "'x' != 'y'")
        self.assertNotEqual(hlib.signature(a), hlib.signature(b))
        self.assertEqual(hlib.signature(a), hlib.signature(a.replace("0.001", "0.123")))


class LauncherTests(unittest.TestCase):
    def test_hooks_run_through_settings_and_missing_script_exits_zero(self):
        with tempfile.TemporaryDirectory() as t:
            root = Path(t).resolve()
            sh([PY, str(SRC / "init.py"), str(root)], root)
            local = json.loads((root / ".claude/settings.local.json").read_text(encoding="utf-8"))
            h = local["hooks"]["PreToolUse"][0]["hooks"][0]
            env = dict(ENV, CLAUDE_PROJECT_DIR=str(root))
            payload = json.dumps({"tool_name": "Bash", "tool_input": {"command": "git push"}, "cwd": str(root)})
            r = subprocess.run([h["command"], *h["args"]], cwd=root, input=payload, capture_output=True,
                               text=True, encoding="utf-8", env=env)
            self.assertEqual(r.returncode, 0, r.stderr)
            self.assertIn('"deny"', r.stdout)
            (root / ".claude/harness/hooks/guard.py").unlink()
            r = subprocess.run([h["command"], *h["args"]], cwd=root, input=payload, capture_output=True,
                               text=True, encoding="utf-8", env=env)
            self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main()
