# 이 복사본에 대해

- 원본: https://github.com/epoko77-ai/im-not-ai (MIT, `LICENSE` 그대로 둠)
- 가져온 커밋: 382d899 (2026-12-06, v2.4.8 이후 main)
- 업데이트: 원본을 clone 해서 이 커밋과 새 커밋 사이 diff 를 보고, 아래 "바꾼 곳"을 지키며 손으로 합친다.

## 바꾼 곳
1. `scripts/stamp_summary.py`(+ `tests/test_stamp_summary.py`) 추가 — 게이트를 돌리고 `final.md` summary 수치를 그 결과로 덮어쓴다. `skills/humanize-korean/SKILL.md` 의 게이트 명령을 이걸로 바꿈. 이유: finalize 뒤 summary 에 자가 추정 변경률(~36%)이 남아 실제(25.2%)와 달랐다.
2. 결산 문장 처리 — `agents/humanize-finalizer.md`, `skills/humanize-korean/references/roles/finalizer.md` 에 "지운 의미 부여 결말은 되살리지 않는다", `SKILL.md` P3 에 "finalize 뒤 게이트가 또 걸리면 그 문장은 삭제가 기본, 완곡어로 덮지 않는다". 이유: finalize 가 지운 결말을 되살리고, 오케스트레이터가 "중요하다고 할 수 있습니다"로 덮었다.

Claude Code 경로만 고쳤다. codex/, gemini, copilot/ 쪽 사본은 원본 그대로다.
