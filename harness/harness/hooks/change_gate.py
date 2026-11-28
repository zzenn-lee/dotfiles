"""Stop hook: decides whether the change loop runs another iteration or stops.

Reads only .claude/run.json (written by check.py), the change's log.md entry count and the git
working-tree fingerprint. Continuing = {"decision": "block", "reason": ...}; stopping = exit 0
(optionally with a systemMessage for the user).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import hlib  # noqa: E402


def stop(root: Path, run: dict | None, reason: str = "", message: str = "") -> None:
    if run is not None and reason:
        run["phase"] = "paused"
        run["reason"] = reason
        hlib.save_run(root, run)
        hlib.write_log_header(root, run)
    if message:
        print(json.dumps({"systemMessage": message}, ensure_ascii=False))
    sys.exit(0)


def cont(root: Path, run: dict, text: str) -> None:
    hlib.save_run(root, run)
    print(json.dumps({"decision": "block", "reason": text}, ensure_ascii=False))
    sys.exit(0)


def decide(root: Path, data: dict) -> None:
    run = hlib.load_run(root)
    if not run or run.get("phase") != "run":
        sys.exit(0)
    sid = data.get("session_id")
    if run.get("session") is None and sid:
        run["session"] = sid
    elif sid and run.get("session") != sid:
        sys.exit(0)  # another session's loop

    change = run["change"]
    log = hlib.change_dir(root, change) / "log.md"
    log_text = hlib.read_text(log) if log.is_file() else ""
    entries = len(hlib.log_entries(log_text))
    diff = hlib.diff_fingerprint(root, change)
    statuses = {k: [v["status"], v.get("count", 0)] for k, v in run["scenarios"].items()}  # lists: JSON round-trip
    last = run.get("last_gate") or {}

    # 1. locks
    for path, h in run.get("locks", {}).items():
        if hlib.file_hash(root / path) != h:
            stop(root, run, f"잠금 바뀜: {path}",
                 f"[{change}] 잠긴 파일이 바뀌어 멈췄어요: {path}. 바뀐 게 맞으면 확인 후 /change-run 으로 다시 잠그세요.")

    # 2. code changed but no log entry for it
    if diff != last.get("diff") and entries <= last.get("entries", 0) and run.get("iter", 0) > 0:
        if last.get("nudged") != run.get("iter"):  # once per iteration
            last.update(nudged=run.get("iter"))
            run["last_gate"] = last
            cont(root, run, f"log.md 에 이번 바퀴 항목이 없어요. docs/changes/{change}/log.md 끝에 "
                            f"'## #{entries + 1} · R-ID/S-ID · 상태 · {hlib.today()}' 와 A/O/R/N 네 줄을 추가하고 턴을 마치세요.")

    run["last_gate"] = {"iter": run.get("iter", 0), "statuses": statuses, "diff": diff, "entries": entries,
                        "nudged": last.get("nudged")}
    status = hlib.run_status(run)
    sc = run["scenarios"]

    # 3. decisions
    if any(v["status"] == "ERROR" for v in sc.values()):
        bad = ", ".join(k for k, v in sc.items() if v["status"] == "ERROR")
        stop(root, run, f"확인 명령 실행 불가: {bad}", f"[{change}] 확인 명령을 실행할 수 없어 멈췄어요 ({bad}). 환경을 확인해 주세요.")
    blocked = [k for k, v in sc.items() if v.get("count", 0) >= 3]
    if blocked:
        k = blocked[0]
        stop(root, run, f"{k} 같은 실패 3번: {sc[k].get('sig', '')}",
             f"[{change}] {k} 가 같은 이유로 3번 실패해 멈췄어요: {sc[k].get('sig', '')}")
    machine = {k: v for k, v in sc.items() if v.get("check") != hlib.HUMAN}
    if all(v["status"] == "PASS" for v in machine.values()):  # also true when every check is 사람
        human = [k for k, v in sc.items() if v["status"] == "HUMAN"]
        if human:
            stop(root, run, "사람 확인 대기: " + ", ".join(human),
                 f"[{change}] 기계 확인은 모두 통과했어요. 사람 확인이 필요해요: {', '.join(human)}")
        if status == "PASS":
            stop(root, run, "완료 → /change-done", f"[{change}] 모든 시나리오 통과. /change-done 으로 반영하세요.")
    if run.get("iter", 0) >= run.get("cap", 10):
        stop(root, run, f"바퀴 상한 {run['cap']}", f"[{change}] 바퀴 상한({run['cap']})에 닿아 멈췄어요.")
    if last and last.get("iter") == run.get("iter") and last.get("diff") == diff \
            and last.get("statuses") == statuses and last.get("entries") == entries:
        stop(root, run, "진전 없음", f"[{change}] 지난 턴과 달라진 게 없어 멈췄어요.")

    run["gate_turns"] = run.get("gate_turns", 0) + 1
    if run["gate_turns"] > run.get("cap", 10) * 3:  # turns without check.py run still end
        stop(root, run, "턴 상한", f"[{change}] 확인 없이 턴만 이어져 멈췄어요 ({run['gate_turns'] - 1}턴).")

    failing = [k for k, v in sc.items() if v["status"] == "FAIL"]
    hint = ""
    if any(sc[k].get("count", 0) >= 2 for k in failing):  # counts only grow for worked-on scenarios
        hint = " 같은 실패가 반복되고 있으니 이번엔 다른 방법으로 접근하세요."
    cont(root, run,
         f"[{change}] 다음 바퀴 ({run.get('iter', 0) + 1}/{run.get('cap', 10)}): tasks.md 의 다음 할 일(또는 실패한 "
         f"{', '.join(failing) or '시나리오'})을 하나 처리 → `check.py run` → log.md 에 항목 하나 → 턴 종료.{hint}")


def main() -> None:
    hlib.use_utf8()
    data = hlib.read_hook_input()
    root = hlib.project_root(data.get("cwd"))
    try:
        decide(root, data)
    except SystemExit:
        raise
    except Exception as e:  # never trap the user in a broken loop
        print(json.dumps({"systemMessage": f"change_gate 오류로 루프를 멈춰요: {e}"}, ensure_ascii=False))
        sys.exit(0)


if __name__ == "__main__":
    main()
