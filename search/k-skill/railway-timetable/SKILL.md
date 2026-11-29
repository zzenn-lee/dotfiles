---
name: railway-timetable
description: Read-only Korail integrated railway timetable lookup covering KTX-family trains. No reservation, payment, cancellation, or seat holding. (조회 전용)
license: MIT
metadata:
  category: travel
  locale: ko-KR
  phase: v1
---

<!-- vendored from NomaDamas/k-skill@c41a117 (MIT) by dotfiles/search/k-skill/sync.py — edit there, not here -->

## 이 설치본의 규칙 (아래 원본 규칙보다 우선)

- **조회 전용.** 검색·비교·링크 정리까지만 해요. 로그인, 장바구니, 결제, 예매, 좌석·자리 잡기, 메시지 보내기는
  하지 않고 공식 페이지 링크를 건네요. 아래 "continue beyond lookup … execution" 규칙은 이 설치본에서 쓰지 않아요.
- 계정 정보나 쿠키를 묻거나 저장하지 않아요.
- 조회는 기본적으로 k-skill 운영자 프록시(`https://k-skill-proxy.nomadamas.org`)를 거쳐요. 검색어와 위치가
  그 서버로 가요. 직접 띄운 프록시를 쓰려면 `KSKILL_PROXY_BASE_URL` 을 설정해요.
- 크롤링 기반 조회(다나와, 당근, 번개장터, 올리브영, 컬리, 영화관, 예매처)는 개인적인 가끔 조회에만 써요.
- 개인 키가 필요한 조회(예: `ODSAY_API_KEY`)는 `~/.config/search/keys.env` 에 있어요. 명령 앞에
  `set -a; . ~/.config/search/keys.env; set +a;` 를 붙여 실행하고, 키 값은 출력하지 않아요.

# railway-timetable — assembled instructions

Runtime mode: generic

## Runtime rules

- Detect capabilities, not product names. Dolshoi credential mode is active only when `DOLSHOI_ACTION_BROKER_URL` is set and `vault-run` is available; CloakBrowser mode is active when the built-in browser tool identifies CloakBrowser or `CLOAKBROWSER_PEEK_TOKEN` is set.
- When the user asks for an action and the official surface supports it lawfully, continue beyond lookup through reversible preparation and execution. Do not declare completion at a result list, deep link, or handoff when the action can still be carried out.
- Immediately before an irreversible external side effect such as payment, message/email delivery, final submission, cancellation, account mutation, or public posting, call `clarify` with the exact target, amount/payload, and effect. Execute only after approval; do not ask again for already-approved reversible steps.
- Preserve hard boundaries for law, required physical presence, CAPTCHA, identity proofing, electronic signatures, and unsupported official surfaces. In those cases, complete the furthest lawful supported step and open or prepare the exact next official step for the user.
- This skill is lookup-oriented. Completion means the requested data is retrieved, summarized with its source (table/endpoint, period, unit), and any requested follow-up action is connected to the official surface that supports it.

## Bundled asset access

- Run bundled helpers directly from `~/.claude/skills/railway-timetable/scripts/` (`python3 ~/.claude/skills/railway-timetable/scripts/<file> <args>`; scripts with a `# /// script` header: `uv run …`).
- Bundled files live in `~/.claude/skills/railway-timetable/`.
- Bundled references are in `~/.claude/skills/railway-timetable/references/` (read them with the Read tool).

# Unified Railway Timetable Lookup

## What this skill does

`railway-timetable`은 코레일 공식 통합 시간표에서 KTX 계열 고속철도 운행 정보를 조회한다.

- KTX: 한국철도공사 공식 공개 XLSX 통합 계획 시간표

모든 경로는 조회 전용이다. 로그인·credential, 예약·예약대기·좌석 선점·결제·취소·자동 재조회는 실행하지 않는다.

## Commands

```bash
uv run ~/.claude/skills/railway-timetable/scripts/railway_timetable.py \
  search --dep 서울 --arr 부산 --date 20260904 \
  --time 0600 --time-limit 1200 --limit 5
```

```bash
uv run ~/.claude/skills/railway-timetable/scripts/railway_timetable.py source
```

## Output

- `count`, `trains[]`, `date`
- 각 열차의 `operator`, `train_no`, `train_type`, `dep`, `arr`, `dep_time`, `arr_time`
- 공식 `source`와 예약 진입 URL

결과는 코레일 통합 공개 계획 시간표이며 실제 운휴·지연, 예약 성공, 좌석 선점을 보장하지 않는다.

## Sources and failure modes

- 코레일: 공개 게시판의 XLSX를 읽는다. 게시판·파일 장애, 적용 시간표 없음, 형식 변경, 구간 결과 없음이 발생할 수 있다.
- CAPTCHA·인증·접근 차단은 우회하지 않고 코레일 공식 페이지를 안내한다.

## Hard boundaries

- 회원 로그인·credential 요청 금지
- 예약·결제·취소·정확한 좌석 선택·자동 polling 금지
- 내부 모바일 API, anti-bot, CAPTCHA, 인증 통제 우회 금지
