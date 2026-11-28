"""SessionStart hook: shows where work stands — the running change's log header and the other
changes, plus a warning if docs/specs was edited outside /change-done."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import hlib  # noqa: E402


def build(root: Path, session_id: str | None) -> str:
    out = []
    run = hlib.load_run(root)
    if run:
        log = hlib.change_dir(root, run["change"]) / "log.md"
        head = hlib.read_text(log).splitlines()[:5] if log.is_file() else []
        state = run.get("phase")
        out.append(f"[하네스] 진행 중인 변경: {run['change']} ({state}{' · ' + run['reason'] if run.get('reason') else ''})")
        out += ["  " + l for l in head if l.strip()]
        if state in ("run", "paused") and run.get("session") and run.get("session") != session_id:
            out.append(f"  이전 세션의 루프예요. 이어 하려면 /change-run {run['change']}")
    others = [c for c in hlib.active_changes(root) if not run or c != run["change"]]
    for c in others:
        out.append(f"[하네스] 대기 중인 변경: {c}")
    wt = root / ".claude" / "worktrees"
    if wt.is_dir():
        for d in sorted(p for p in wt.iterdir() if p.is_dir()):
            out.append(f"[하네스] 다른 worktree 에서 진행 중: {d.name}")
    try:
        st = hlib.git(root, "status", "--porcelain", "--", "docs/specs").stdout.strip()
        if st and not (run and run.get("phase") == "done"):
            out.append("[하네스] 주의: docs/specs 가 /change-done 밖에서 바뀌어 있어요 (git status 확인)")
    except Exception:
        pass
    return "\n".join(out)


def main() -> None:
    hlib.use_utf8()
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except Exception:
        data = {}
    try:
        text = build(hlib.project_root(data.get("cwd")), data.get("session_id"))
    except Exception:
        text = ""
    if text:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": text}},
                         ensure_ascii=False))
    sys.exit(0)


if __name__ == "__main__":
    main()
