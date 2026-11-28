"""PreToolUse hook: blocks git push / reset --hard / clean -f, edits to docs/specs outside
change-done, and edits to locked files while a loop runs. Bash-based edits are caught later by
change_gate (lock hashes) and session_start (specs diff warning)."""
from __future__ import annotations

import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import hlib  # noqa: E402

BLOCKED_GIT = [
    (re.compile(r"\bgit\b[^|;&]*\bpush\b"), "git push 는 사람이 터미널에서 직접 해요"),
    (re.compile(r"\bgit\b[^|;&]*\breset\b[^|;&]*--hard\b"), "git reset --hard 는 막혀 있어요"),
    (re.compile(r"\bgit\b[^|;&]*\bclean\b[^|;&]*\s-[a-zA-Z]*f"), "git clean -f 는 막혀 있어요"),
]
EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}, ensure_ascii=False))
    sys.exit(0)


def check(data: dict) -> None:
    tool = data.get("tool_name", "")
    inp = data.get("tool_input") or {}
    if tool == "Bash":
        cmd = inp.get("command", "")
        for pat, why in BLOCKED_GIT:
            if pat.search(cmd):
                deny(why)
        return
    if tool not in EDIT_TOOLS:
        return
    path = inp.get("file_path") or inp.get("notebook_path")
    if not path:
        return
    root = hlib.project_root(data.get("cwd"))
    r = hlib.rel(root, path)
    run = hlib.load_run(root)
    phase = run.get("phase") if run else None
    specs_prefix = "docs/specs/"
    if r.startswith(specs_prefix) and phase != "done":
        deny("docs/specs 는 /change-done 으로만 바뀌어요. 변경은 docs/changes/<이름>/delta.md 에 적으세요")
    if run and phase == "run":
        locks = {hlib.rel(root, p) for p in run.get("locks", {})}
        if r in locks:
            deny(f"루프 중 잠긴 파일이에요: {r}. 바꿔야 하면 멈추고 사람에게 물어보세요")


def main() -> None:
    hlib.use_utf8()
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except Exception:
        sys.exit(0)
    try:
        check(data)
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)  # a broken guard must not block work


if __name__ == "__main__":
    main()
