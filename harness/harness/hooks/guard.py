"""PreToolUse hook: blocks git push / reset --hard / clean -f and `check.py … --relock`, edits to
docs/specs outside change-done, to .claude/run.json and .claude/harness/, and to locked files while
a loop runs. Bash-based edits are caught later by
change_gate (lock hashes) and session_start (specs diff warning)."""
from __future__ import annotations

import json
import os
import re
import shlex
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import hlib  # noqa: E402

EDIT_TOOLS = {"Edit", "Write", "MultiEdit", "NotebookEdit"}
SPLIT = re.compile(r"\|\||&&|[;|&\n]")


def git_problem(cmd: str) -> str | None:
    """Why a shell command must not run, judged by the git subcommand (not substrings)."""
    if re.search(r"(^|\s)--relock(\s|$)", cmd):
        return "잠금 다시 저장(--relock)은 사람이 바뀐 내용을 확인한 뒤 직접 실행해요"
    for part in SPLIT.split(cmd):
        try:
            tokens = shlex.split(part, posix=True)
        except ValueError:
            tokens = part.split()
        while tokens and re.match(r"^\w+=", tokens[0]):  # FOO=bar git ...
            tokens.pop(0)
        if not tokens or os.path.basename(tokens[0]).lower() not in ("git", "git.exe"):
            continue
        i = 1
        while i < len(tokens) and tokens[i].startswith("-"):  # git -C dir / -c k=v / --no-pager
            i += 2 if tokens[i] in ("-C", "-c", "--git-dir", "--work-tree") else 1
        sub = tokens[i] if i < len(tokens) else ""
        rest = tokens[i + 1:]
        if sub == "push":
            return "git push 는 사람이 터미널에서 직접 해요"
        if sub == "reset" and "--hard" in rest:
            return "git reset --hard 는 막혀 있어요"
        if sub == "clean" and any(t == "--force" or re.match(r"^-[a-zA-Z]*f", t) for t in rest):
            return "git clean -f 는 막혀 있어요"
    return None


def deny(reason: str) -> None:
    print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse",
                                             "permissionDecision": "deny",
                                             "permissionDecisionReason": reason}}, ensure_ascii=False))
    sys.exit(0)


def check(data: dict) -> None:
    tool = data.get("tool_name", "")
    inp = data.get("tool_input") or {}
    if tool == "Bash":
        why = git_problem(inp.get("command", ""))
        if why:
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
    if r == hlib.rel(root, ".claude/run.json") or r.startswith(hlib.rel(root, ".claude/harness") + "/"):
        deny("하네스 상태와 코드는 check.py 와 init.py 만 바꿔요")
    specs_prefix = "docs/specs/"
    if r.startswith(specs_prefix) and phase != "done":
        deny("docs/specs 는 /change-done 으로만 바뀌어요. 변경은 docs/changes/<이름>/delta.md 에 적으세요")
    if run and phase == "run":
        locks = {hlib.rel(root, p) for p in run.get("locks", {})}
        if r in locks:
            deny(f"루프 중 잠긴 파일이에요: {r}. 바꿔야 하면 멈추고 사람에게 물어보세요")


def main() -> None:
    hlib.use_utf8()
    data = hlib.read_hook_input()
    try:
        check(data)
    except SystemExit:
        raise
    except Exception:
        sys.exit(0)  # a broken guard must not block work


if __name__ == "__main__":
    main()
