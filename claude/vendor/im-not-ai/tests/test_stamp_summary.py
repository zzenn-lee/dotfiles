"""stamp_summary.py — 게이트 결과로 HUMANIZE-SUMMARY 수치를 덮어쓰는지 (dotfiles 로컬 추가)."""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts" / "stamp_summary.py"

BEFORE = "우리 팀은 이 문제를 논의했습니다. 출퇴근 시간이 줄어 생산성이 오릅니다.\n"
AFTER = """우리 팀은 이 문제를 논의했습니다. 출퇴근 시간이 줄어서 생산성이 오릅니다.

<!-- HUMANIZE-SUMMARY
run_id: t
metrics:
  char_in: 999
  char_out: 999
  change_rate: ~36%
  self_check: 6/6
self_check:
  - 변경률 30% 이하: ❌
-->
"""


def run(tmp: Path, after: str) -> tuple[int, str, str]:
    b, a = tmp / "01_input.txt", tmp / "final.md"
    b.write_text(BEFORE, encoding="utf-8")
    a.write_text(after, encoding="utf-8")
    p = subprocess.run([sys.executable, str(SCRIPT), "--before", str(b), "--after", str(a),
                        "--genre", "report"], capture_output=True, text=True, encoding="utf-8")
    return p.returncode, p.stdout, a.read_text(encoding="utf-8")


def test_overwrites_self_reported_numbers(tmp_path):
    code, out, final = run(tmp_path, AFTER)
    assert code in (0, 1)
    assert "[P0 문자율]" in out and "gate:" in out          # 게이트 출력은 그대로 보인다
    assert "~36%" not in final and "999" not in final
    assert "% (게이트)" in final and f"gate: exit {code}" in final
    assert "- 변경률 30% 이하: ✅" in final
    assert final.startswith("우리 팀은 이 문제를 논의했습니다. 출퇴근 시간이 줄어서")  # 본문은 그대로


def test_no_block_leaves_file_alone(tmp_path):
    body = "우리 팀은 이 문제를 논의했습니다.\n"
    code, _, final = run(tmp_path, body)
    assert final == body and code in (0, 1)
