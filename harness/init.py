"""Install or update the harness in a project.

    python  <dotfiles>/harness/init.py [project_dir]      (macOS / Linux)
    py -3   <dotfiles>\\harness\\init.py [project_dir]     (Windows)

- Copies skills to .claude/skills/ and the hook code to .claude/harness/ (overwrites: harness-owned).
- Creates CLAUDE.md, docs/, ref/ only where missing (never overwrites your documents).
- Writes this PC's hook wiring into .claude/settings.local.json (git-ignored) using this Python.
Run it again after cloning on another PC, or to update the harness.
"""
from __future__ import annotations

import json
import shutil
import subprocess
import sys
from pathlib import Path

SRC = Path(__file__).resolve().parent
SKILLS = ["harness-init", "research", "change-new", "change-run", "change-done"]
MARK_START = "<!-- harness:start -->"
MARK_END = "<!-- harness:end -->"
GITIGNORE = [".claude/settings.local.json", ".claude/run.json", ".claude/worktrees/",
             "docs/changes/*/logs/", "__pycache__/"]
ALLOW = ["Bash(python3 .claude/harness/check.py:*)", "Bash(python .claude/harness/check.py:*)",
         "Bash(py -3 .claude/harness/check.py:*)"]


def say(msg: str) -> None:
    print(msg)


def copy_tree(src: Path, dst: Path) -> None:
    if dst.exists():
        shutil.rmtree(dst)
    shutil.copytree(src, dst, ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "tests"))


def write_if_missing(path: Path, text: str, made: list[str], root: Path) -> None:
    if path.exists():
        return
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")
    made.append(path.relative_to(root).as_posix())


def install_claude_md(root: Path, made: list[str]) -> None:
    template = (SRC / "template" / "CLAUDE.md").read_text(encoding="utf-8")
    target = root / "CLAUDE.md"
    if not target.exists():
        target.write_text(template, encoding="utf-8", newline="\n")
        made.append("CLAUDE.md")
        return
    text = target.read_text(encoding="utf-8-sig")
    section = template[template.index(MARK_START):template.index(MARK_END) + len(MARK_END)]
    if MARK_START in text and MARK_END in text:
        new = text[:text.index(MARK_START)] + section + text[text.index(MARK_END) + len(MARK_END):]
    else:
        new = text.rstrip("\n") + "\n\n" + section + "\n"
    if new != text:
        target.write_text(new, encoding="utf-8", newline="\n")
        made.append("CLAUDE.md (하네스 섹션)")


def hook(python: str, script: str, timeout: int) -> dict:
    return {"type": "command", "command": python,
            "args": ["${CLAUDE_PROJECT_DIR}/.claude/harness/hooks/" + script], "timeout": timeout}


def is_ours(entry: dict) -> bool:
    return any(".claude/harness/hooks/" in " ".join([h.get("command", "")] + h.get("args", []))
               for h in entry.get("hooks", []))


def install_settings(root: Path) -> None:
    python = Path(sys.executable).as_posix()
    local = root / ".claude" / "settings.local.json"
    data = json.loads(local.read_text(encoding="utf-8-sig")) if local.exists() else {}
    hooks = data.setdefault("hooks", {})
    wanted = {
        "SessionStart": {"hooks": [hook(python, "session_start.py", 15)]},
        "PreToolUse": {"matcher": "Bash|Edit|Write|MultiEdit|NotebookEdit",
                       "hooks": [hook(python, "guard.py", 15)]},
        "Stop": {"hooks": [hook(python, "change_gate.py", 120)]},
    }
    for event, entry in wanted.items():
        kept = [e for e in hooks.get(event, []) if not is_ours(e)]
        hooks[event] = kept + [entry]
    status = (root / ".claude" / "harness" / "hooks" / "statusline.py").as_posix()
    data["statusLine"] = {"type": "command", "command": f'"{python}" "{status}"'}
    local.parent.mkdir(parents=True, exist_ok=True)
    local.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    shared = root / ".claude" / "settings.json"
    sdata = json.loads(shared.read_text(encoding="utf-8-sig")) if shared.exists() else {}
    allow = sdata.setdefault("permissions", {}).setdefault("allow", [])
    for rule in ALLOW:
        if rule not in allow:
            allow.append(rule)
    shared.write_text(json.dumps(sdata, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def install_gitignore(root: Path) -> None:
    gi = root / ".gitignore"
    lines = gi.read_text(encoding="utf-8-sig").splitlines() if gi.exists() else []
    add = [l for l in GITIGNORE if l not in lines]
    if add:
        lines += (["", "# harness"] if lines else ["# harness"]) + add
        gi.write_text("\n".join(lines) + "\n", encoding="utf-8")


def main() -> int:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass
    if sys.version_info < (3, 9):
        say("Python 3.9 이상이 필요해요")
        return 1
    root = Path(sys.argv[1] if len(sys.argv) > 1 else ".").resolve()
    root.mkdir(parents=True, exist_ok=True)
    if subprocess.run(["git", "rev-parse", "--git-dir"], cwd=root, capture_output=True).returncode != 0:
        subprocess.run(["git", "init", "-q"], cwd=root, check=True)
        say("git init")

    for name in SKILLS:
        copy_tree(SRC / "skills" / name, root / ".claude" / "skills" / name)
    copy_tree(SRC / "harness", root / ".claude" / "harness")

    made: list[str] = []
    install_claude_md(root, made)
    t = SRC / "template"
    write_if_missing(root / "docs" / "architecture.md", (t / "docs" / "architecture.md").read_text(encoding="utf-8"), made, root)
    write_if_missing(root / "docs" / "specs" / ".gitkeep", "", made, root)
    write_if_missing(root / "docs" / "changes" / "archive" / ".gitkeep", "", made, root)
    write_if_missing(root / "ref" / "INDEX.md", (t / "ref" / "INDEX.md").read_text(encoding="utf-8"), made, root)
    write_if_missing(root / "ref" / "topics" / ".gitkeep", "", made, root)
    install_gitignore(root)
    install_settings(root)

    say(f"하네스 설치: {root}")
    say("  스킬: " + ", ".join(SKILLS))
    say("  훅: session_start · guard · change_gate · statusline (이 PC: .claude/settings.local.json)")
    if made:
        say("  새로 만든 문서: " + ", ".join(made))
    say("다음: 이 폴더에서 새 Claude Code 세션을 열고 /harness-init")
    return 0


if __name__ == "__main__":
    sys.exit(main())
