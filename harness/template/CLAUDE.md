# {{프로젝트 이름}}

<!-- harness:start -->
## 문서
- 현재 기능: docs/specs/ · 구조: docs/architecture.md · 진행 중: docs/changes/ · 참고: ref/INDEX.md

## 작업 방식
- 새 기능과 동작이 바뀌는 수정은 /change-new 로 변경부터 만든다
- 동작이 안 바뀌는 수정(오타, 이름 바꾸기, 주석, 포맷)은 바로 하고 커밋 메시지만 남긴다
- 구현은 /change-run, 끝나면 /change-done. 바퀴마다 log.md 에 한 항목
- 조사한 자료는 /research 로 ref/ 카드를 남기고 INDEX.md 에 한 줄 추가
- 하네스 명령: `python3 .claude/harness/check.py …` (Windows: `py -3 .claude/harness/check.py …`)

## 절대 규칙
1. 확인 명령과 잠긴 테스트를 바꿔서 통과시키지 않는다. 바꿔야 하면 멈추고 묻는다
2. 통과는 check.py 가 본 종료 코드로만 판단한다
3. 못 한 것과 확인 안 된 것을 숨기지 않는다
<!-- harness:end -->

## 명령
- 실행: {{실행 명령}}
- 테스트: {{테스트 명령}}
