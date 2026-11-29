# 새 Windows PC 세팅: (선택) 도구 설치 → 스킬 연결. 여러 번 실행해도 돼요.
#   git clone https://github.com/zzenn-lee/dotfiles.git $HOME\workspace\dotfiles
#   powershell -ExecutionPolicy Bypass -File $HOME\workspace\dotfiles\bootstrap.ps1 [-InstallTools]
#
# 검색 MCP(search/install-mac.sh)는 macOS 전용이라 여기서는 깔지 않아요. 스킬과 하네스는 Windows 에서도 돼요.
param([switch]$InstallTools)
$ErrorActionPreference = "Stop"
$Dir = Split-Path -Parent $MyInvocation.MyCommand.Path
function Step($t) { Write-Host "`n> $t" -ForegroundColor Cyan }

if ($InstallTools) {
  Step "도구 설치 (winget)"
  if (-not (Get-Command winget -ErrorAction SilentlyContinue)) { throw "winget 이 없어요. Microsoft Store 의 '앱 설치 관리자'를 먼저 설치하세요." }
  $ids = @("Git.Git", "Python.Python.3.12", "OpenJS.NodeJS.LTS", "astral-sh.uv", "GitHub.cli", "BurntSushi.ripgrep.MSVC")
  foreach ($id in $ids) {
    winget install --id $id -e --silent --accept-package-agreements --accept-source-agreements | Out-Null
    Write-Host "  ok $id"
  }
  Write-Host "  새 터미널을 열어야 PATH 가 반영돼요."
}

Step "스킬 연결 ($HOME\.claude\skills)"
$skillsDir = Join-Path $HOME ".claude\skills"
New-Item -ItemType Directory -Force -Path $skillsDir | Out-Null
$sources = @()
$sources += Get-ChildItem -Directory (Join-Path $Dir "claude\skills")
$sources += Get-ChildItem -Directory (Join-Path $Dir "search\skills")
$sources += Get-ChildItem -Directory (Join-Path $Dir "search\k-skill")
foreach ($src in $sources) {
  $dst = Join-Path $skillsDir $src.Name
  if (Test-Path $dst) {
    $item = Get-Item $dst -Force
    if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { Write-Host "  ! $dst 가 이미 있어서 건너뜀"; continue }
    Remove-Item $dst -Force -Recurse
  }
  try {
    New-Item -ItemType SymbolicLink -Path $dst -Target $src.FullName -ErrorAction Stop | Out-Null
    Write-Host "  ok $($src.Name) (링크)"
  } catch {
    # 링크 권한이 없으면(개발자 모드 꺼짐) 디렉터리 정션으로
    cmd /c mklink /J "$dst" "$($src.FullName)" | Out-Null
    Write-Host "  ok $($src.Name) (정션)"
  }
}

Step "끝"
Write-Host "- 프로젝트에 하네스 깔기: cd 내프로젝트; py -3 $Dir\harness\init.py  → 새 세션에서 /harness-init"
Write-Host "- k-skill 조회 스킬의 셸 예시(curl, set -a)는 Git Bash 기준이에요. Claude Code 는 Windows 에서 Git Bash 로 명령을 실행해요."
