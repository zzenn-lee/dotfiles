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

function Link($src, $dst) {
  if (Test-Path $dst) {
    $item = Get-Item $dst -Force
    if (-not ($item.Attributes -band [IO.FileAttributes]::ReparsePoint)) { Write-Host "  ! $dst 가 이미 있어서 건너뜀"; return }
    Remove-Item $dst -Force -Recurse
  }
  $isDir = (Get-Item $src).PSIsContainer
  try {
    New-Item -ItemType SymbolicLink -Path $dst -Target $src -ErrorAction Stop | Out-Null
    Write-Host "  ok $dst (링크)"
  } catch {
    if ($isDir) { cmd /c mklink /J "$dst" "$src" | Out-Null; Write-Host "  ok $dst (정션)" }
    else { Copy-Item $src $dst -Force; Write-Host "  ok $dst (복사 — 링크 권한 없음, dotfiles 를 고치면 다시 실행)" }
  }
}

Step "외부 스킬 (claude\vendor, 고정 커밋)"
git -C $Dir submodule update --init --recursive

Step "스킬·에이전트·전역 규칙 연결 ($HOME\.claude)"
$skillsDir = Join-Path $HOME ".claude\skills"
$agentsDir = Join-Path $HOME ".claude\agents"
New-Item -ItemType Directory -Force -Path $skillsDir, $agentsDir | Out-Null
$sources = @()
$sources += Get-ChildItem -Directory (Join-Path $Dir "claude\skills")
$sources += Get-ChildItem -Directory (Join-Path $Dir "search\skills")
$sources += Get-ChildItem -Directory (Join-Path $Dir "search\k-skill")
foreach ($src in $sources) { Link $src.FullName (Join-Path $skillsDir $src.Name) }
$im = Join-Path $Dir "claude\vendor\im-not-ai"
# humanize-korean 은 스크립트를 스킬 폴더 안에서 찾아야 해요 → 진짜 폴더 + 항목별 링크
$hk = Join-Path $skillsDir "humanize-korean"
if ((Test-Path $hk) -and ((Get-Item $hk -Force).Attributes -band [IO.FileAttributes]::ReparsePoint)) { Remove-Item $hk -Force -Recurse }
if ((Test-Path $hk) -and -not (Test-Path (Join-Path $hk ".from-dotfiles"))) { Write-Host "  ! $hk 가 이미 있어서 건너뜀" }
else {
  New-Item -ItemType Directory -Force -Path $hk | Out-Null
  New-Item -ItemType File -Force -Path (Join-Path $hk ".from-dotfiles") | Out-Null
  foreach ($f in Get-ChildItem (Join-Path $im "skills\humanize-korean")) { Link $f.FullName (Join-Path $hk $f.Name) }
  Link (Join-Path $im "scripts") (Join-Path $hk "scripts")
}
foreach ($s in "humanize", "humanize-scan", "humanize-redo") { Link (Join-Path $im "skills\$s") (Join-Path $skillsDir $s) }
foreach ($a in "humanize-monolith", "humanize-diagnostician", "humanize-finalizer") { Link (Join-Path $im "agents\$a.md") (Join-Path $agentsDir "$a.md") }
Link (Join-Path $Dir "claude\CLAUDE.md") (Join-Path $HOME ".claude\CLAUDE.md")

Step "자주 쓰는 읽기 명령 허용 ($HOME\.claude\settings.json 에 합침)"
py -3 (Join-Path $Dir "claude\install_settings.py")

Step "끝"
Write-Host "- 프로젝트에 하네스 깔기: cd 내프로젝트; py -3 $Dir\harness\init.py  → 새 세션에서 /harness-init"
Write-Host "- k-skill 조회 스킬의 셸 예시(curl, set -a)는 Git Bash 기준이에요. Claude Code 는 Windows 에서 Git Bash 로 명령을 실행해요."
