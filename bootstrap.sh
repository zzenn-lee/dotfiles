#!/usr/bin/env bash
# 새 Mac 한 번에 세팅: 도구 설치 → 스킬 연결 → 검색 도구 설치. 여러 번 실행해도 돼요.
#   git clone https://github.com/zzenn-lee/dotfiles.git ~/workspace/dotfiles && bash ~/workspace/dotfiles/bootstrap.sh
set -euo pipefail
DIR="$(cd "$(dirname "$0")" && pwd)"
step() { printf '\n▶ %s\n' "$1"; }

step "Homebrew"
if ! command -v brew >/dev/null; then
  echo "Homebrew 가 없어요. https://brew.sh 의 설치 명령을 먼저 실행한 뒤 다시 돌려 주세요."; exit 1
fi
brew bundle --file "$DIR/Brewfile"

step "Claude Code"
if ! command -v claude >/dev/null; then
  echo "Claude Code 가 없어요: https://code.claude.com 에서 설치한 뒤 'claude' 로 한 번 로그인하고 다시 돌려 주세요."; exit 1
fi

link() {  # link <src> <dst>: 이미 있는 실제 파일/폴더는 건드리지 않음
  if [[ -e "$2" && ! -L "$2" ]]; then echo "  ⚠ $2 가 이미 있어서 건너뜀"; return; fi
  ln -sfn "$1" "$2" && echo "  ✓ ${2/#$HOME/~}"
}

step "외부 스킬 (claude/vendor, 고정 커밋)"
git -C "$DIR" submodule update --init --recursive

step "스킬·에이전트·전역 규칙 연결 (~/.claude)"
mkdir -p "$HOME/.claude/skills" "$HOME/.claude/agents"
for d in "$DIR"/claude/skills/*/; do link "${d%/}" "$HOME/.claude/skills/$(basename "$d")"; done
# im-not-ai (한국어 AI 말투 다듬기): 스킬 4개 + 실제로 쓰는 서브에이전트 3개
IM="$DIR/claude/vendor/im-not-ai"
# humanize-korean 은 스크립트(저장소 맨 위 scripts/)를 스킬 폴더 안에서 찾을 수 있어야 해요 → 진짜 폴더 + 항목별 링크
hk="$HOME/.claude/skills/humanize-korean"
[[ -L "$hk" ]] && rm "$hk"
if [[ -e "$hk" && ! -e "$hk/.from-dotfiles" ]]; then echo "  ⚠ $hk 가 이미 있어서 건너뜀"
else
  mkdir -p "$hk" && touch "$hk/.from-dotfiles"
  for f in "$IM"/skills/humanize-korean/*; do ln -sfn "$f" "$hk/$(basename "$f")"; done
  ln -sfn "$IM/scripts" "$hk/scripts" && echo "  ✓ ~/.claude/skills/humanize-korean (+ scripts)"
fi
for s in humanize humanize-scan humanize-redo; do link "$IM/skills/$s" "$HOME/.claude/skills/$s"; done
for a in humanize-monolith humanize-diagnostician humanize-finalizer; do link "$IM/agents/$a.md" "$HOME/.claude/agents/$a.md"; done
link "$DIR/claude/CLAUDE.md" "$HOME/.claude/CLAUDE.md"

step "자주 쓰는 읽기 명령 허용 (~/.claude/settings.json 에 합침)"
python3 "$DIR/claude/install_settings.py"

step "검색 도구 (search/)"
bash "$DIR/search/install-mac.sh"

step "끝"
cat <<MSG
- 키 넣기: bash $DIR/search/bin/set-key <이름>   (목록: bash $DIR/search/bin/set-key)
- 프로젝트에 하네스 깔기: cd 내프로젝트 && python3 $DIR/harness/init.py  → 새 세션에서 /harness-init
MSG
