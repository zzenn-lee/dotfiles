# dotfiles

Claude Code 같은 AI 에이전트 설정(규칙, 스킬, hook)을 Mac·Windows에서 같이 쓰려고 모아 둔 저장소예요.

## 구조

```
claude/
├─ CLAUDE.md             전역 규칙: 한국어를 사람 말투로 (~/.claude/CLAUDE.md 로 연결)
├─ permissions.json      자주 쓰는 읽기 명령 허용 (install_settings.py 가 ~/.claude/settings.json 에 합침)
├─ skills/
│  └─ explain/SKILL.md   /explain — 코드나 변경을 위에서 아래로(목적 → 아키텍처 → 파일 트리 → 세부) 한 번에 설명
└─ vendor/im-not-ai/     /humanize-korean — 한국어 AI 말투 다듬기 (epoko77-ai/im-not-ai, MIT, submodule 고정 커밋)
search/                  네이버·구글·소셜·지도·숙소 검색 도구 설치와 키 설정 (macOS) — search/README.md
├─ skills/search/        /search — 생활 정보 검색: 계획 확인 → 협찬 표시·장단점·출처 등급 → 아티팩트 리포트
└─ k-skill/              한국 생활 조회 스킬 14개 (NomaDamas/k-skill, 고정 커밋, 조회 전용)
harness/                 프로젝트마다 복사하는 최소 하네스: 요구사항·변경·AORR 루프·조사 — harness/README.md
bootstrap.sh · Brewfile  새 Mac 한 번에 세팅
bootstrap.ps1            새 Windows 한 번에 세팅
```


## 한 번에 세팅

```bash
# Mac
git clone https://github.com/zzenn-lee/dotfiles.git ~/workspace/dotfiles && bash ~/workspace/dotfiles/bootstrap.sh
```
```powershell
# Windows
git clone https://github.com/zzenn-lee/dotfiles.git $HOME\workspace\dotfiles
powershell -ExecutionPolicy Bypass -File $HOME\workspace\dotfiles\bootstrap.ps1 -InstallTools
```

- Mac: `Brewfile` 의 도구 설치 → submodule 받기 → 스킬·에이전트·`CLAUDE.md` 연결 → `search/install-mac.sh` (MCP·k-skill·/search).
- clone 할 때 `--recurse-submodules` 를 붙이거나, bootstrap 이 대신 받아요.
- Windows: (선택) winget 으로 Git·Python·Node·uv·gh 설치 → 스킬 연결(`claude/skills`, `search/skills`, `search/k-skill`). 검색 MCP 는 Mac 전용이에요.

## 하나씩 설치

스킬 폴더를 `~/.claude/skills/` 아래에 링크해요.

Mac
```bash
ln -s "$PWD/claude/skills/explain" ~/.claude/skills/explain
```

Windows (PowerShell, 관리자 또는 개발자 모드)
```powershell
New-Item -ItemType SymbolicLink -Path "$env:USERPROFILE\.claude\skills\explain" -Target "$PWD\claude\skills\explain"
```
