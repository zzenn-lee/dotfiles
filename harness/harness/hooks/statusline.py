"""Status line: one line from .claude/run.json, e.g. `엔진연동 · #3 · RETRY · R-001/S1✗ R-001/S2…`."""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
import hlib  # noqa: E402

MARK = {"PASS": "✓", "OK": "✓", "FAIL": "✗", "ERROR": "!", "HUMAN": "…", "TODO": "·"}


def line(root: Path) -> str:
    run = hlib.load_run(root)
    if not run:
        n = len(hlib.active_changes(root))
        return f"idle · 변경 {n}개" if n else "idle"
    marks = " ".join(f"{k.split('/')[-1] if len({x.split('/')[0] for x in run['scenarios']}) == 1 else k}"
                     f"{MARK.get(v['status'], '?')}" for k, v in run["scenarios"].items())
    text = f"{run['change']} · #{run.get('iter', 0)}/{run.get('cap', 10)} · {hlib.run_status(run)} · {marks}"
    if run.get("phase") == "paused" and run.get("reason"):
        text += f" · ⏸ {run['reason'][:40]}"
    return text


def main() -> None:
    hlib.use_utf8()
    try:
        data = json.loads(sys.stdin.read() or "{}")
    except Exception:
        data = {}
    cwd = (data.get("workspace") or {}).get("current_dir") or data.get("cwd")
    try:
        print(line(hlib.project_root(cwd)))
    except Exception:
        print("harness")


if __name__ == "__main__":
    main()
