"""Harness command line: the only writer of loop state (.claude/run.json) and of the log.md header.

  check.py next-id                      next free requirement ID
  check.py fingerprint R-005            기준 hash of a requirement block in docs/specs
  check.py start <change> [--cap N]     lock delta + tests, check RED, start or resume the loop
  check.py start <change> --relock      (person only) accept changed locked files after review
  check.py pause [이유]                  stop the loop at the next turn end
  check.py run [R-001/S1 ...]           run all checks of the change; named ones = worked on now
  check.py human <R-ID/S-ID> ok|fail    record a human check
  check.py all                          run every check in docs/specs (+ the running change)
  check.py done <change>                verify, then merge delta into docs/specs
  check.py archive <change>             move the change to archive, clear the loop
  check.py worktree <change>            run a change in parallel in its own git worktree
  check.py finish-worktree <change>     merge the worktree branch back and remove the worktree
  check.py status [--json]              current loop state

Exit codes: 0 ok · 1 error (needs a human) · 2 not passing yet.
"""
from __future__ import annotations

import json
import re
import shutil
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import hlib  # noqa: E402

DEFAULT_CAP = 10


def die(msg: str, code: int = 1) -> None:
    print(msg)
    sys.exit(code)


def load_delta(root: Path, change: str) -> dict:
    p = hlib.change_dir(root, change) / "delta.md"
    if not p.is_file():
        die(f"없음: {hlib.rel(root, p)} — /change-new 로 먼저 만드세요")
    return hlib.parse_delta(hlib.read_text(p))


def lock_hashes(root: Path, change: str, delta: dict) -> dict:
    """delta.md, the change's locked tests, and the harness' own code (so a check cannot be
    weakened by editing check.py or the hooks)."""
    cdir = hlib.change_dir(root, change)
    locks = {hlib.rel(root, cdir / "delta.md"): hlib.file_hash(cdir / "delta.md")}
    for path in delta["locks"]:
        locks[hlib.rel(root, path)] = hlib.file_hash(root / path)
    harness = root / ".claude" / "harness"
    for f in sorted(harness.glob("**/*.py")) if harness.is_dir() else []:
        if "__pycache__" not in f.parts:
            locks[hlib.rel(root, f)] = hlib.file_hash(f)
    return locks


def changed_locks(root: Path, run: dict) -> list[str]:
    return [p for p, h in run.get("locks", {}).items() if hlib.file_hash(root / p) != h]


# ---------- commands ----------

def cmd_next_id(root: Path, args: list[str]) -> int:
    print(hlib.next_id(root))
    return 0


def cmd_fingerprint(root: Path, args: list[str]) -> int:
    if not args:
        die("사용: check.py fingerprint R-005")
    fp = hlib.fingerprint(root, args[0])
    if fp is None:
        die(f"{args[0]} 가 docs/specs 에 없어요")
    print(fp)
    return 0


def _cap(args: list[str]) -> int | None:
    if "--cap" not in args:
        return None
    i = args.index("--cap")
    if i + 1 >= len(args) or not args[i + 1].isdigit() or int(args[i + 1]) < 1:
        die("--cap 뒤에 1 이상의 숫자를 주세요 (예: --cap 20)")
    return int(args[i + 1])


def cmd_start(root: Path, args: list[str]) -> int:
    if not args:
        die("사용: check.py start <change> [--cap N]")
    change = args[0]
    cap = _cap(args)
    relock = "--relock" in args
    cdir = hlib.change_dir(root, change)
    for name in ("proposal.md", "delta.md", "tasks.md", "log.md"):
        if not (cdir / name).is_file():
            die(f"없음: {hlib.rel(root, cdir / name)}")
    delta = load_delta(root, change)
    scen = hlib.delta_scenarios(delta)
    empty = [r["id"] for r in delta["added"] + delta["modified"] if not r["scenarios"]]
    if empty:
        die("시나리오(#### S1 …)가 없는 요구사항: " + ", ".join(empty))
    if delta["orphan_checks"]:
        die("시나리오 제목(#### S1) 밖에 있는 확인: 줄: " + ", ".join(sorted(set(delta["orphan_checks"]))))
    if not scen:
        die("delta.md 에 시나리오(#### S1 …)가 없어요")
    missing = [s["key"] for s in scen if not s["check"]]
    if missing:
        die("확인: 줄이 없는 시나리오: " + ", ".join(missing))
    for path in delta["locks"]:
        if not (root / path).is_file():
            die(f"잠금 파일이 없어요: {path} — 테스트를 먼저 쓰세요")

    run = hlib.load_run(root)
    if run and run.get("change") != change:
        if run.get("phase") in ("run", "paused"):
            die(f"이 폴더에서 '{run['change']}' 루프가 진행 중이에요. 동시에 하려면: check.py worktree {change}")
        if run.get("phase") == "done":
            die(f"'{run['change']}' 가 반영됐지만 아직 보관 전이에요 — check.py archive {run['change']} 를 먼저")
    if run and run.get("change") == change and run.get("phase") == "done":
        die(f"이미 반영했어요 — check.py archive {change}")

    if run and run.get("change") == change:  # resume
        changed = changed_locks(root, run)
        if changed and not relock:
            die("잠긴 파일이 바뀌어 있어요: " + ", ".join(changed) + "\n"
                "사람이 바뀐 내용을 확인한 뒤 직접 실행해야 해요 (Claude 는 실행할 수 없어요):\n"
                f"  python3 .claude/harness/check.py start {change} --relock   (Windows: py -3 …)")
        for key, v in run["scenarios"].items():
            if v["status"] == "ERROR" or v.get("count", 0) >= 3:
                v["count"] = 0
                if v["status"] == "ERROR":
                    v["status"] = "FAIL"
        known = run["scenarios"]
        for s in scen:  # delta may have been edited and re-approved
            known.setdefault(s["key"], {"status": "HUMAN" if s["check"] == hlib.HUMAN else "TODO",
                                        "sig": "", "count": 0})
            known[s["key"]]["check"] = s["check"]
        for key in list(known):
            if key not in {s["key"] for s in scen}:
                del known[key]
        run.update(phase="run", session=None, reason="", gate_turns=0, locks=lock_hashes(root, change, delta))
        if cap:
            run["cap"] = cap
        hlib.save_run(root, run)
        hlib.write_log_header(root, run)
        print(f"이어 하기: {change} · iter {run['iter']}/{run['cap']}" + (" · 잠금 다시 저장" if changed else ""))
        return 0

    # new run: RED check for ADDED machine scenarios
    red_fail = []
    for s in scen:
        if s["kind"] != "added" or s["check"] == hlib.HUMAN or s["key"].split("/")[1] in delta["red_exempt"] \
                or s["key"] in delta["red_exempt"]:  # MODIFIED keeps existing behaviour: no RED check
            continue
        res = hlib.run_check(s["check"], root)
        if res["status"] == "PASS":
            red_fail.append(f"{s['key']} 이미 통과 (`{s['check']}`)")
        elif res["status"] == "ERROR":
            die(f"{s['key']} 확인 명령을 실행할 수 없어요: {res['sig']} — 환경을 먼저 준비하세요")
    if red_fail:
        die("RED 아님 — 테스트가 아직 아무것도 확인하지 못해요:\n  " + "\n  ".join(red_fail)
            + "\n테스트를 고치거나, 의도한 것이면 delta.md 잠금에 'RED 면제: S1' 을 적으세요.")

    run = {
        "change": change, "session": None, "phase": "run", "reason": "",
        "iter": 0, "cap": cap or DEFAULT_CAP, "created": hlib.today(),
        "scenarios": {s["key"]: {"status": "HUMAN" if s["check"] == hlib.HUMAN else "TODO",
                                 "check": s["check"], "sig": "", "count": 0} for s in scen},
        "locks": lock_hashes(root, change, delta),
        "last_gate": {}, "gate_turns": 0,
    }
    hlib.save_run(root, run)
    hlib.write_log_header(root, run)
    print(f"루프 시작: {change} · 시나리오 {len(scen)}개 · 상한 {run['cap']}")
    return 0


def _require_run(root: Path) -> dict:
    run = hlib.load_run(root)
    if not run:
        die("진행 중인 루프가 없어요 — check.py start <change>")
    return run


def cmd_run(root: Path, args: list[str]) -> int:
    """Run every machine check of the change. Only the scenarios named in args (the ones worked on
    this iteration) count toward "same failure 3 times"; without args, every failure counts."""
    run = _require_run(root)
    if run["phase"] == "done":
        die("이미 반영 단계예요")
    unknown = [a for a in args if a not in run["scenarios"]]
    if unknown:
        die("없는 시나리오: " + ", ".join(unknown) + " (예: R-001/S1)")
    changed = changed_locks(root, run)
    if changed:
        die("잠긴 파일이 바뀌어 있어요: " + ", ".join(changed) + " — 멈추고 사람에게 물어보세요")
    run["phase"] = "run"
    run["reason"] = ""
    for v in run["scenarios"].values():  # a person said "not yet": ask again after this fix
        if v["check"] == hlib.HUMAN and v["status"] == "FAIL":
            v["status"] = "HUMAN"
    targets = set(args)
    results = []
    worst = 0
    for key, v in run["scenarios"].items():
        if v["check"] == hlib.HUMAN:
            continue
        res = hlib.run_check(v["check"], root)
        counted = not targets or key in targets
        if res["status"] == "PASS":
            v.update(status="PASS", sig="", count=0)
        else:
            same = v["status"] in ("FAIL", "ERROR") and v.get("sig") == res["sig"]
            if counted:
                v["count"] = v.get("count", 0) + 1 if same else 1
            elif not same:
                v["count"] = 0
            v.update(status=res["status"], sig=res["sig"])
            worst = max(worst, 1 if res["status"] == "ERROR" else 2)
        mark = "*" if key in targets else " "
        results.append(f"{mark}{key:<12} {v['status']:<5} {v.get('sig', '')}")
        if res["status"] != "PASS" and res["output"].count("\n") > 20:
            logs = hlib.change_dir(root, run["change"]) / "logs"
            out = logs / f"{run['iter'] + 1}-{key.replace('/', '-')}.txt"
            hlib.write_text_atomic(out, res["output"])
            results.append(f"{'':<13} 전체 출력: {hlib.rel(root, out)}")
    run["iter"] = run.get("iter", 0) + 1
    hlib.save_run(root, run)
    hlib.write_log_header(root, run)
    print(f"iter {run['iter']}/{run['cap']} · {hlib.run_status(run)}")
    print("\n".join(results) if results else "(실행할 기계 확인 없음)")
    pending = [k for k, v in run["scenarios"].items() if v["status"] == "HUMAN"]
    if pending:
        print("사람 확인 대기: " + ", ".join(pending))
    return worst


def cmd_human(root: Path, args: list[str]) -> int:
    if len(args) < 2 or args[1] not in ("ok", "fail"):
        die("사용: check.py human R-001/S2 ok|fail")
    run = _require_run(root)
    v = run["scenarios"].get(args[0])
    if not v:
        die(f"시나리오가 없어요: {args[0]}")
    if args[1] == "ok":
        v.update(status="OK", sig="", count=0)
    else:
        sig = " ".join(args[2:]) or "사람 확인 실패"
        same = v["status"] == "FAIL" and v.get("sig") == sig
        v.update(status="FAIL", sig=sig, count=v.get("count", 0) + 1 if same else 1)
        v["check"] = v.get("check") or hlib.HUMAN
    hlib.save_run(root, run)
    hlib.write_log_header(root, run)
    print(f"{args[0]} → {v['status']}")
    return 0


def _run_all(root: Path, extra: list[dict]) -> tuple[int, list[str]]:
    rows, worst = [], 0
    for item in hlib.all_spec_checks(root) + extra:
        if item["check"] == hlib.HUMAN:
            continue
        res = hlib.run_check(item["check"], root)
        rows.append(f"{item['key']:<12} {res['status']:<5} {res['sig']}")
        if res["status"] != "PASS":
            worst = max(worst, 1 if res["status"] == "ERROR" else 2)
    return worst, rows


def cmd_all(root: Path, args: list[str]) -> int:
    run = hlib.load_run(root)
    extra = []
    if run:
        extra = [{"key": k, "check": v["check"]} for k, v in run["scenarios"].items()]
    worst, rows = _run_all(root, extra)
    print("\n".join(rows) if rows else "(확인 명령 없음)")
    print("전체 통과" if worst == 0 else "통과 못 함")
    return worst


# ---------- merge ----------

TABLE_HEAD = ["| ID | 요구사항 | 추가된 변경 |", "|----|----------|-------------|"]


def _spec_file(root: Path, area: str) -> Path:
    return hlib.specs_dir(root) / f"{area}.md"


def _ensure_spec(path: Path, area: str) -> list[str]:
    if path.is_file():
        return hlib.read_text(path).splitlines()
    return [f"# {area}", "", *TABLE_HEAD, ""]


def _table_end(lines: list[str]) -> int:
    """Index just after the ID table; creates the table under the title if the file has none."""
    last = None
    for i, l in enumerate(lines):
        if l.startswith("|"):
            last = i
        elif last is not None and l.strip():
            break
    if last is not None:
        return last + 1
    at = 1 if lines and lines[0].startswith("# ") else 0
    lines[at:at] = ["", *TABLE_HEAD]
    return at + 1 + len(TABLE_HEAD)


def _renumber(root: Path, folder: Path, delta: dict) -> dict:
    """Give ADDED requirements whose ID is already in docs/specs the next free IDs, in every
    markdown file of the change folder."""
    taken = set()
    for f in hlib.spec_files(root):
        taken |= set(hlib.spec_blocks(hlib.read_text(f)).keys())
    mapping, reserved = {}, set()
    for r in delta["added"]:
        if r["id"] in taken:
            new = hlib.next_id(root, reserved | {int(x[2:]) for x in taken})
            reserved.add(int(new[2:]))
            mapping[r["id"]] = new
    for p in list(folder.glob("*.md")) if mapping else []:
        text = hlib.read_text(p)
        for old, new in mapping.items():
            text = re.sub(rf"\b{old}\b", new, text)
        hlib.write_text_atomic(p, text)
    return mapping


def check_bases(root: Path, delta: dict) -> None:
    for r in delta["modified"] + delta["removed"]:
        fp = hlib.fingerprint(root, r["id"])
        if fp is None:
            die(f"{r['id']} 가 docs/specs 에 없어요 — 다른 변경이 먼저 지웠을 수 있어요")
        if r["base"] and fp != r["base"]:
            die(f"{r['id']} 기준이 달라요 (delta {r['base']} ≠ specs {fp}) — 다른 변경이 먼저 바꿨어요. "
                f"delta 를 지금 specs 에 맞게 고치고 사람 확인을 받으세요")


def merge_delta(root: Path, folder: Path, change: str, date: str) -> list[str]:
    """Apply a change's delta.md (in `folder`) to docs/specs of `root`. Returns touched paths."""
    delta = hlib.parse_delta(hlib.read_text(folder / "delta.md"))
    if not delta["area"]:
        die("delta.md 첫 줄에 '영역: <이름>' 이 필요해요")
    check_bases(root, delta)
    mapping = _renumber(root, folder, delta)
    if mapping:
        delta = hlib.parse_delta(hlib.read_text(folder / "delta.md"))
        print("ID 바뀜: " + ", ".join(f"{a} → {b}" for a, b in mapping.items()))
    touched = []
    sp = _spec_file(root, delta["area"])
    if delta["added"]:
        lines = _ensure_spec(sp, delta["area"])
        for r in delta["added"]:
            lines.insert(_table_end(lines), f"| {r['id']} | {r['title']} | {date}-{change} |")
            if lines and lines[-1].strip():
                lines.append("")
            lines += r["block"]
        hlib.write_text_atomic(sp, "\n".join(lines).rstrip("\n") + "\n")
        touched.append(hlib.rel(root, sp))
    for r in delta["modified"] + delta["removed"]:
        f, flines, (s, e) = hlib.find_requirement(root, r["id"])
        if r in delta["modified"]:
            flines[s:e] = r["block"] + [""]
            flines = [re.sub(rf"^\| {r['id']} \|[^|]*\|", f"| {r['id']} | {r['title']} |", l) for l in flines]
        else:
            del flines[s:e]
            flines = [l for l in flines if not l.startswith(f"| {r['id']} |")]
        hlib.write_text_atomic(f, "\n".join(flines).rstrip("\n") + "\n")
        touched.append(hlib.rel(root, f))
    added = [r["id"] for r in delta["added"]]
    ref = root / "ref"
    if ref.is_dir() and added:
        for p in ref.glob("**/*.md"):
            t = hlib.read_text(p)
            if f"change:{change}" in t:
                hlib.write_text_atomic(p, t.replace(f"change:{change}", ", ".join(added)))
                touched.append(hlib.rel(root, p))
    print(f"specs 반영: {hlib.rel(root, sp)} · ADDED {len(delta['added'])} · "
          f"MODIFIED {len(delta['modified'])} · REMOVED {len(delta['removed'])}")
    return sorted(set(touched))


def cmd_done(root: Path, args: list[str]) -> int:
    if not args:
        die("사용: check.py done <change>")
    change = args[0]
    run = hlib.load_run(root)
    if not run or run.get("change") != change:
        die(f"'{change}' 의 루프 기록이 없어요 — 먼저 /change-run")
    if run.get("phase") == "done":
        die(f"이미 반영했어요 — check.py archive {change}")
    changed = changed_locks(root, run)
    if changed:
        die("잠긴 파일이 루프 뒤에 바뀌었어요: " + ", ".join(changed) + " — 사람이 확인하고 --relock 후 다시 돌려야 해요")
    current = {s["key"]: s["check"] for s in hlib.delta_scenarios(load_delta(root, change))}
    if current != {k: v["check"] for k, v in run["scenarios"].items()}:
        die("delta.md 의 시나리오·확인 명령이 루프 때와 달라요 — /change-run 으로 다시 확인하세요")
    bad = [k for k, v in run["scenarios"].items() if v["status"] not in ("PASS", "OK")]
    if bad:
        die("아직 통과 못 한 시나리오: " + ", ".join(bad), 2)
    delta = load_delta(root, change)
    if not delta["area"]:
        die("delta.md 첫 줄에 '영역: <이름>' 이 필요해요")
    in_worktree = hlib.is_linked_worktree(root)
    if not in_worktree:
        check_bases(root, delta)

    worst, rows = _run_all(root, [{"key": k, "check": v["check"]} for k, v in run["scenarios"].items()])
    print("전체 확인:\n" + ("\n".join(rows) if rows else "(없음)"))
    if worst:
        die("전체 확인에서 실패가 있어요 — 되돌림 문제를 먼저 고치세요", worst)

    run["phase"] = "done"
    hlib.save_run(root, run)
    if in_worktree:
        print("worktree 라서 specs 반영은 본 폴더에 합칠 때(check.py finish-worktree) 해요")
    else:
        merge_delta(root, hlib.change_dir(root, change), change, hlib.today())
    print("다음: 구조 변경이면 architecture.md 갱신 → log.md 에 DONE 항목 → check.py archive " + change)
    return 0


def cmd_archive(root: Path, args: list[str]) -> int:
    if not args:
        die("사용: check.py archive <change>")
    change = args[0]
    src = hlib.change_dir(root, change)
    if not src.is_dir():
        die(f"없음: {hlib.rel(root, src)}")
    run = hlib.load_run(root)
    if not run or run.get("change") != change or run.get("phase") != "done":
        die("check.py done 을 먼저 실행하세요")
    hlib.write_log_header(root, run)
    dst = hlib.changes_dir(root) / "archive" / f"{hlib.today()}-{change}"
    dst.parent.mkdir(parents=True, exist_ok=True)
    shutil.move(str(src), str(dst))
    hlib.run_path(root).unlink(missing_ok=True)
    print(f"보관: {hlib.rel(root, dst)}")
    return 0


# ---------- worktrees ----------

def cmd_worktree(root: Path, args: list[str]) -> int:
    if not args:
        die("사용: check.py worktree <change>")
    change = args[0]
    for need in (".claude/harness", ".claude/skills"):
        tracked = hlib.git(root, "ls-files", "--", need).stdout.strip()
        dirty = hlib.git(root, "status", "--porcelain", "--", need).stdout.strip()
        if not tracked or dirty:
            die(f"{need} 가 커밋돼 있어야 worktree 에서도 하네스가 돌아요 — 먼저 커밋하세요")
    wt = root / ".claude" / "worktrees" / change
    if wt.exists():
        die(f"이미 있어요: {hlib.rel(root, wt)}")
    r = hlib.git(root, "worktree", "add", "-b", f"change/{change}", str(wt))
    if r.returncode != 0:
        die("git worktree 실패: " + (r.stderr or r.stdout).strip())
    local = root / ".claude" / "settings.local.json"
    if local.is_file():
        (wt / ".claude").mkdir(parents=True, exist_ok=True)
        shutil.copy2(local, wt / ".claude" / "settings.local.json")
    src = hlib.change_dir(root, change)
    moved, kept = [], []
    if src.is_dir():
        delta = hlib.parse_delta(hlib.read_text(src / "delta.md")) if (src / "delta.md").is_file() else {"locks": []}
        run = hlib.load_run(root)
        busy = {hlib.rel(root, p) for p in (run or {}).get("locks", {})}
        for path in delta["locks"]:  # tests written by /change-new travel with the change
            f = root / path
            if not f.is_file():
                continue
            (wt / path).parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(f, wt / path)
            tracked = hlib.git(root, "ls-files", "--error-unmatch", path).returncode == 0
            if tracked or hlib.rel(root, path) in busy:
                kept.append(path)
            else:
                f.unlink()
                moved.append(path)
        dst = hlib.change_dir(wt, change)
        dst.parent.mkdir(parents=True, exist_ok=True)
        shutil.copytree(src, dst, dirs_exist_ok=True)
        shutil.rmtree(src)
        moved.insert(0, hlib.rel(root, src) + "/")
    print(f"worktree: {wt}")
    if moved:
        print("옮김: " + ", ".join(moved))
    if kept:
        print("복사만 함 (본 폴더에도 남음, 본 폴더 쪽 수정은 직접 정리하세요): " + ", ".join(kept))
    print(f"새 터미널에서:  cd \"{wt}\"  →  claude  →  /change-run {change}")
    return 0


def _main_checkout(root: Path) -> Path | None:
    r = hlib.git(root, "worktree", "list", "--porcelain")
    for line in r.stdout.splitlines():
        if line.startswith("worktree "):
            return Path(line[9:].strip())
    return None


def cmd_finish_worktree(root: Path, args: list[str]) -> int:
    if not args:
        die("사용: check.py finish-worktree <change>")
    change = args[0]
    main = _main_checkout(root)
    if not main or main.resolve() == root.resolve():
        die("worktree 안에서 실행하세요")
    if hlib.git(root, "status", "--porcelain").stdout.strip():
        die("worktree 에 커밋 안 된 변경이 있어요 — /change-done 의 커밋을 먼저 하세요")
    branch = f"change/{change}"
    base = hlib.git(main, "branch", "--show-current").stdout.strip()
    staged = hlib.git(main, "diff", "--cached", "--name-only").stdout.strip()
    if staged:
        die("본 폴더에 staged 된 변경이 있어요 — 먼저 커밋하거나 unstage 하세요")
    r = hlib.git(main, "merge", "--no-ff", "--no-commit", branch)
    if r.returncode != 0:
        hlib.git(main, "merge", "--abort")
        die(f"'{base}' 에 합치다 충돌이 나서 되돌렸어요. 본 폴더에 커밋 안 된 작업(다른 변경의 루프 등)이 같은 파일을 "
            f"건드리고 있으면, 그 변경을 먼저 /change-done 으로 커밋한 뒤 다시 실행하세요. git 메시지:\n"
            + (r.stdout + r.stderr).strip())
    archived = sorted((hlib.changes_dir(main) / "archive").glob(f"*-{change}"))
    if not archived:
        hlib.git(main, "merge", "--abort")
        die("합친 결과에 보관된 변경 폴더가 없어요 — worktree 에서 check.py archive 를 먼저 하세요")
    folder = archived[-1]
    try:
        touched = merge_delta(main, folder, change, folder.name[:10])
    except BaseException:
        hlib.git(main, "merge", "--abort")
        raise
    hlib.git(main, "add", "--", *touched, hlib.rel(main, folder))
    ids = sorted(set(re.findall(r"\bR-\d{3,}\b", hlib.read_text(folder / "delta.md"))))
    c = hlib.git(main, "commit", "--no-edit", "-m", f"change: {change} ({', '.join(ids)})",
                 "-m", f"merge {branch} into {base}; specs 반영")
    if c.returncode != 0:
        die("커밋 실패: " + (c.stdout + c.stderr).strip())
    print(f"합침: {branch} → {base} (specs 반영 포함)")
    print(f"정리: 이 세션을 닫고 본 폴더에서 `git worktree remove \"{root}\"` 와 `git branch -d {branch}`")
    return 0


def cmd_pause(root: Path, args: list[str]) -> int:
    run = _require_run(root)
    if run.get("phase") != "run":
        print(f"이미 멈춰 있어요 ({run.get('phase')})")
        return 0
    run["phase"] = "paused"
    run["reason"] = " ".join(args) or "사람이 멈춤"
    hlib.save_run(root, run)
    hlib.write_log_header(root, run)
    print(f"멈춤: {run['change']} — 이어 하려면 /change-run")
    return 0


# ---------- status ----------

def cmd_status(root: Path, args: list[str]) -> int:
    run = hlib.load_run(root)
    info = {"run": None, "changes": hlib.active_changes(root)}
    if run:
        info["run"] = {"change": run["change"], "phase": run["phase"], "status": hlib.run_status(run),
                       "iter": run["iter"], "cap": run["cap"], "reason": run.get("reason", ""),
                       "scenarios": hlib.scenario_summary(run)}
    if "--json" in args:
        print(json.dumps(info, ensure_ascii=False))
    elif run:
        r = info["run"]
        print(f"{r['change']} · {r['status']} · iter {r['iter']}/{r['cap']} · {r['scenarios']}"
              + (f" · {r['reason']}" if r["reason"] else ""))
    else:
        print(f"루프 없음 · 변경 {len(info['changes'])}개")
    return 0


COMMANDS = {
    "next-id": cmd_next_id, "fingerprint": cmd_fingerprint, "start": cmd_start, "run": cmd_run,
    "human": cmd_human, "all": cmd_all, "done": cmd_done, "archive": cmd_archive,
    "worktree": cmd_worktree, "finish-worktree": cmd_finish_worktree, "status": cmd_status,
    "pause": cmd_pause,
}


def main(argv: list[str]) -> int:
    hlib.use_utf8()
    if not argv or argv[0] not in COMMANDS:
        print(__doc__)
        return 1
    root = hlib.project_root(None)
    return COMMANDS[argv[0]](root, argv[1:])


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
