#!/usr/bin/env python3
"""verify_gates.py 를 돌리고, 그 결과로 final.md 의 HUMANIZE-SUMMARY 수치를 덮어쓴다.

(dotfiles 로컬 추가 — 원본 im-not-ai 에는 없음. LOCAL.md 참고)

summary 블록은 monolith 가 윤문 직후 자가 추정으로 쓰고, finalize·수동 보정 뒤에는
아무도 고치지 않아 게이트 수치와 어긋났다. 게이트를 돌릴 때마다 이 스크립트로 돌리면
블록의 char_in/char_out/change_rate/gate 와 자체검증 '변경률' 줄이 마지막 게이트
결과와 항상 같다. 인자와 exit code 는 verify_gates.py 와 똑같다.

    python3 scripts/stamp_summary.py --before 01_input.txt --after final.md --genre report
"""
from __future__ import annotations

import contextlib
import io
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import console as _console  # noqa: E402
import verify_gates as _vg  # noqa: E402

_BLOCK_RE = re.compile(r"(<!--\s*HUMANIZE-SUMMARY\b)(.*?)(-->)", re.DOTALL)


def _set_metric(body: str, key: str, value: str) -> str:
    """metrics: 아래 `  key: …` 줄을 바꾸고, 없으면 metrics: 바로 밑에 넣는다."""
    line_re = re.compile(rf"^([ \t]*){re.escape(key)}:.*$", re.M)
    if line_re.search(body):
        return line_re.sub(lambda m: f"{m.group(1)}{key}: {value}", body, count=1)
    if re.search(r"^metrics:[ \t]*$", body, re.M):
        return re.sub(r"^(metrics:[ \t]*)$", rf"\1\n  {key}: {value}", body, count=1, flags=re.M)
    return f"\nmetrics:\n  {key}: {value}" + body


def stamp(after_text: str, before_plain: str, report: dict, code: int) -> str:
    m = _BLOCK_RE.search(after_text)
    if not m:
        return after_text  # 블록이 없으면 손대지 않는다(청크 출력 등)
    after_plain = _vg.strip_summary_block(after_text)
    rate = report["change_rate"]["rate"] * 100
    body = m.group(2)
    body = _set_metric(body, "char_in", str(len(before_plain)))
    body = _set_metric(body, "char_out", str(len(after_plain)))
    body = _set_metric(body, "change_rate", f"{rate:.1f}% (게이트)")
    body = _set_metric(body, "gate", f"exit {code} — {report['gate']['verdict']}")
    mark = "✅" if rate < 30 else "❌"
    body = re.sub(r"^([ \t]*- 변경률[^:\n]*:)[ \t]*\S+.*$", rf"\1 {mark}", body, count=1, flags=re.M)
    return after_text[: m.start(2)] + body + after_text[m.end(2):]


def main(argv: list[str] | None = None) -> int:
    argv = list(sys.argv[1:] if argv is None else argv)
    buf = io.StringIO()
    with contextlib.redirect_stdout(buf):
        code = _vg.main(argv + ([] if "--json" in argv else ["--json"]))
    out = buf.getvalue()
    start = out.rfind("\n{\n")
    text, raw = (out, None) if start < 0 else (out[: start + 1], out[start + 1:])
    print(text if "--json" not in argv else out, end="")
    if code == 3 or raw is None:
        return code
    report = json.loads(raw)

    after_path = argv[argv.index("--after") + 1]
    before_path = argv[argv.index("--before") + 1]
    before_plain = _vg.strip_summary_block(_vg._read(before_path))
    after_text = _vg._read(after_path)
    new = stamp(after_text, before_plain, report, code)
    if new != after_text:
        with open(after_path, "w", encoding="utf-8", newline="\n") as f:
            f.write(new)
        print(f"[summary] {os.path.basename(after_path)} 의 HUMANIZE-SUMMARY 수치를 게이트 결과로 갱신")
    return code


if __name__ == "__main__":
    sys.exit(_console.run_gate(main))
