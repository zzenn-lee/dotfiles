"""Merge dotfiles/claude/permissions.json into ~/.claude/settings.json (adds; removes only `_removed`).

    python3 claude/install_settings.py        (Windows: py -3 claude\\install_settings.py)
"""
import json
import os
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
TARGET = Path.home() / ".claude" / "settings.json"


def main() -> int:
    data = {}
    if TARGET.exists():
        try:
            data = json.loads(TARGET.read_text(encoding="utf-8-sig"))
        except ValueError as e:
            print(f"{TARGET} 를 읽을 수 없어 건드리지 않았어요: {e}")
            return 1
        shutil.copy2(TARGET, TARGET.with_name("settings.json.bak-dotfiles"))
    rules = json.loads((HERE / "permissions.json").read_text(encoding="utf-8"))
    perms = data.setdefault("permissions", {})
    added = 0
    for kind in ("allow", "deny"):
        cur = perms.setdefault(kind, [])
        new = [r for r in rules.get(kind, []) if r not in cur]
        cur.extend(new)
        added += len(new)
    for gone in rules.get("_removed", []):  # rules this file used to add
        for kind in ("allow", "deny"):
            if gone in perms.get(kind, []):
                perms[kind].remove(gone)
    TARGET.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(TARGET.parent), suffix=".json")
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)
        f.write("\n")
    os.replace(tmp, TARGET)
    print(f"  규칙 {added}개 추가 (허용 {len(perms['allow'])} · 금지 {len(perms.get('deny', []))})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
