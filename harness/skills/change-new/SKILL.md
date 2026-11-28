---
name: change-new
description: Use when the user asks for a new feature or a behavior change in a project that has docs/changes/ (the harness) — e.g. "/change-new 점프", "점프 기능 넣어 줘", "~하게 바꿔 줘", "~ 추가해 줘". Not for typo/rename/comment/format-only edits, which are done directly.
argument-hint: "<변경이름>"
---

# change-new

Create one change: `docs/changes/<이름>/` with proposal.md, delta.md, tasks.md, log.md, and the
tests its scenarios run — then get the user's OK. Do not implement the feature here.

`PY` below = `python3` (macOS/Linux) or `py -3` (Windows). Run from the project root.

## Steps

1. **Name.** Use the argument, else derive a short Korean or kebab name from the request. If
   `docs/changes/<이름>/` exists, stop and say so.
2. **Ask once** (one message, only what is missing): 무엇을 / 왜 / 범위 밖. Skip if the request
   already says it.
3. **Read** `docs/specs/` (current truth), `docs/architecture.md`, open changes in `docs/changes/`,
   and `ref/INDEX.md` for cards that bear on this.
4. **IDs.** `PY .claude/harness/check.py next-id` gives the next free `R-NNN`; number further new
   requirements upward from it. For each existing requirement you change or remove, get its
   `PY .claude/harness/check.py fingerprint R-NNN` and write it as `기준:`.
5. **Write the four files** in the exact formats below.
6. **Write the tests** that the machine `확인:` commands run (tests first). List every test file
   under `## 잠금`. Run each ADDED scenario's check once: it must FAIL now (RED). If one passes
   because it checks existing behavior, add `- RED 면제: S3 — 이유`.
7. **Show** a short summary (requirements, scenarios with their checks, tasks) and ask
   "이대로 할까요?". On yes, offer `/change-run`.

Every scenario needs a `확인:` line: a command in backticks whose exit code 0 means pass, or `사람`
when only a person can judge it. Prefer commands; use `사람` only for look-and-feel.

## proposal.md

```markdown
# <이름>
왜: <한 줄>
무엇을: <한두 줄>
범위 밖: <한 줄>
영향: specs/<영역>.md · 구조 변경: 예 (<무엇>) | 아니오
```

## delta.md

```markdown
영역: <specs 파일 이름, 확장자 없이 — 예: engine>

## ADDED
### R-001 <요구사항 제목>
<~하면, ~는 ~한다. 한 문장>
#### S1 <시나리오 제목>
- WHEN <조건>
- THEN <결과>
- 확인: `<명령>`
#### S2 <시나리오 제목>
- WHEN …
- THEN …
- 확인: 사람

## MODIFIED
### R-005 <제목>   기준: <fingerprint>
<바뀐 뒤 전체 내용: 요구 문장 + 모든 시나리오>

## REMOVED
### R-009 <제목>   기준: <fingerprint> · 이유: <한 줄>

## 잠금
- tests/test_<무엇>.py
```

Leave out empty sections. One requirement = one behavior; split if it says "and".

## tasks.md

```markdown
- [x] 0 테스트 작성 (S1, S2)
- [ ] 1 <할 일> (R-001/S1)
- [ ] 2 <할 일> (R-001/S1)
```

Small steps, each tied to the scenarios it moves. A REMOVED requirement adds a task to delete its tests.

## log.md

```markdown
# log · <이름>
status: WIP · iter: 0/10
```

check.py rewrites this header later; you only append entries during /change-run.
