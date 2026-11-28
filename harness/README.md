# harness

프로젝트마다 복사해 쓰는 최소 하네스예요. 변경 하나를 **제안 → 루프로 구현 → 본 스펙에 반영**하고, 바퀴마다 AORR(Act · Observe · Reason · Repeat) 기록을 남겨요. 통과 여부는 Claude의 말이 아니라 `check.py`가 확인 명령의 종료 코드로 판단해요.

## 설치

```bash
cd 내프로젝트
python3 ~/workspace/dotfiles/harness/init.py          # Windows: py -3 %USERPROFILE%\workspace\dotfiles\harness\init.py
# 이 폴더에서 새 Claude Code 세션을 열고
/harness-init
```

- 다시 실행하면 스킬과 훅만 새 버전으로 바뀌고, 문서(CLAUDE.md, docs/, ref/)는 건드리지 않아요.
- 훅 연결은 git에 안 올라가는 `.claude/settings.local.json`에만 들어가요. **다른 PC에서 clone하면 `init.py`를 한 번 실행**하세요.

## 쓰는 법

| 하고 싶은 것 | 하는 말 |
|---|---|
| 새 기능, 동작이 바뀌는 수정 | "점프 넣어 줘" 또는 `/change-new 점프` → 확인 → `/change-run` → `/change-done` |
| 오타, 이름 바꾸기, 주석, 포맷 | 그냥 말하면 바로 고쳐요 (change 없음) |
| 자료 조사 | `/research 질문` (빠르게: 질문 끝에 "빠르게") |
| 지금 뭐 하고 있었지? | 상태 줄, 또는 `python3 .claude/harness/check.py status` |
| 두 변경 동시에 | 루프 중에 다른 변경을 `/change-run` 하면 worktree 를 만들어 주고, 새 터미널에서 그 폴더로 `claude` |

## 프로젝트에 깔리는 것

```
CLAUDE.md                     문서 위치, 작업 방식, 절대 규칙 3개, 명령
ref/INDEX.md · <종류>/<id>.md · topics/<주제>.md      참고 자료 카드와 정리
docs/specs/<영역>.md          지금 프로젝트가 하는 일 (완료된 요구사항만)
docs/architecture.md          구조 (matklad식)
docs/changes/<이름>/          proposal · delta · tasks · log (진행 중)
docs/changes/archive/         끝난 변경
.claude/skills/               harness-init · research · change-new · change-run · change-done
.claude/harness/              check.py · hlib.py · hooks/ (session_start · guard · change_gate · statusline)
.claude/settings.local.json   이 PC 의 훅 연결 (git 제외)
.claude/run.json              루프 상태 (git 제외)
```

## 루프가 멈추는 때

같은 시나리오가 같은 이유로 3번 실패 · 바퀴 상한(기본 10) · 잠긴 테스트나 delta.md가 바뀜 · 확인 명령 실행 불가 · 지난 턴과 달라진 게 없음 · 기계 확인 전부 통과(→ 사람 확인 또는 `/change-done`). 멈춘 이유에 답하고 `/change-run`을 다시 부르면 이어서 해요.

잠긴 파일(delta.md, 잠긴 테스트, 하네스 코드)이 바뀌어 멈췄다면, 바뀐 내용을 직접 확인한 뒤 **자기 터미널에서** `python3 .claude/harness/check.py start <이름> --relock` 을 실행해요 (Claude는 이 명령을 못 써요). 돌고 있는 루프를 세우려면 `check.py pause`.

## 막는 것

`git push`(사람이 직접) · `git reset --hard` · `git clean -f` · `--relock` · `/change-done` 밖에서 `docs/specs/` 수정 · `.claude/run.json`·`.claude/harness/` 수정 · 루프 중 잠긴 테스트 수정. Bash로 우회한 수정은 잠금 지문으로 다음 턴 끝에 잡혀요.

## 개발

```bash
python3 -m unittest discover -s harness/tests -v     # 33개: 파싱, check.py 전체 흐름, 훅, init, 병렬 worktree, 검토 회귀
```
표준 라이브러리만 써요 (Python 3.9+). 설계 근거는 하네스 작업판 아티팩트에 있어요.
