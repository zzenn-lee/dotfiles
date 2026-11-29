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

step "스킬 연결 (~/.claude/skills)"
mkdir -p "$HOME/.claude/skills"
for d in "$DIR"/claude/skills/*/; do
  name="$(basename "$d")"; dst="$HOME/.claude/skills/$name"
  if [[ -e "$dst" && ! -L "$dst" ]]; then echo "  ⚠ $dst 가 이미 있어서 건너뜀"; continue; fi
  ln -sfn "${d%/}" "$dst" && echo "  ✓ $name"
done

step "검색 도구 (search/)"
bash "$DIR/search/install-mac.sh"

step "끝"
cat <<MSG
- 키 넣기: bash $DIR/search/bin/set-key <이름>   (목록: bash $DIR/search/bin/set-key)
- 프로젝트에 하네스 깔기: cd 내프로젝트 && python3 $DIR/harness/init.py  → 새 세션에서 /harness-init
MSG
