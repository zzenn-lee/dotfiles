"""Vendor selected NomaDamas/k-skill skills at a pinned commit, without the runtime `npx` fetch.

Each upstream SKILL.md is a stub that downloads its real instructions with
`npx -y @nomadamas/k-skill@0 instruct <skill>` on every use. Here we take the generic-runtime
instructions from the same commit (the CLI's snapshot fixtures), copy the helper scripts and
references, and rewrite every CLI call to run the local files. Third-party CLIs are pinned.

    python3 search/k-skill/sync.py [--commit SHA] [--src path/to/k-skill-clone]

Updating is deliberate: change COMMIT (or pass --commit), run, read the diff, commit.
"""
from __future__ import annotations

import argparse
import re
import shutil
import subprocess
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
COMMIT = "c41a117"
REPO = "https://github.com/NomaDamas/k-skill.git"
PINNED_CLIS = {"daiso": "1.3.2", "bunjang-cli": "0.2.1"}
SKILLS = [l.strip() for l in (HERE / "skills.txt").read_text(encoding="utf-8").splitlines()
          if l.strip() and not l.startswith("#")]
CLI = "npx -y @nomadamas/k-skill@0"
LOCAL_RULES = """## 이 설치본의 규칙 (아래 원본 규칙보다 우선)

- **조회 전용.** 검색·비교·링크 정리까지만 해요. 로그인, 장바구니, 결제, 예매, 좌석·자리 잡기, 메시지 보내기는
  하지 않고 공식 페이지 링크를 건네요. 아래 "continue beyond lookup … execution" 규칙은 이 설치본에서 쓰지 않아요.
- 계정 정보나 쿠키를 묻거나 저장하지 않아요.
- 조회는 기본적으로 k-skill 운영자 프록시(`https://k-skill-proxy.nomadamas.org`)를 거쳐요. 검색어와 위치가
  그 서버로 가요. 직접 띄운 프록시를 쓰려면 `KSKILL_PROXY_BASE_URL` 을 설정해요.
- 크롤링 기반 조회(다나와, 당근, 번개장터, 올리브영, 컬리, 영화관, 예매처)는 개인적인 가끔 조회에만 써요.
- 개인 키가 필요한 조회(예: `ODSAY_API_KEY`)는 `~/.config/search/keys.env` 에 있어요. 명령 앞에
  `set -a; . ~/.config/search/keys.env; set +a;` 를 붙여 실행하고, 키 값은 출력하지 않아요.

"""


def fetch(commit: str) -> Path:
    tmp = Path(tempfile.mkdtemp(prefix="k-skill-"))
    subprocess.run(["git", "clone", "-q", REPO, str(tmp)], check=True)
    subprocess.run(["git", "checkout", "-q", commit], cwd=tmp, check=True)
    return tmp


def runner(script: Path) -> str:
    head = script.read_text(encoding="utf-8", errors="replace")[:400] if script.is_file() else ""
    if script.suffix == ".py":
        return "uv run" if "# /// script" in head else "python3"
    if script.suffix in (".js", ".mjs", ".cjs"):
        return "node"
    return "bash"


def rewrite(text: str, name: str, skill_dir: Path) -> str:
    base = f"~/.claude/skills/{name}"
    out = []
    for line in text.splitlines():
        if f"{CLI} update" in line:
            continue  # updates happen through sync.py, not at run time
        if f"{CLI} exec {name} scripts/<file>" in line:
            out.append(f"- Run bundled helpers directly from `{base}/scripts/` "
                       f"(`python3 {base}/scripts/<file> <args>`; scripts with a `# /// script` header: `uv run …`).")
            continue
        if f"{CLI} path {name} <relative-path>" in line:
            out.append(f"- Bundled files live in `{base}/`.")
            continue
        if f"{CLI} read {name} references/<file>" in line:
            out.append(f"- Bundled references are in `{base}/references/` (read them with the Read tool).")
            continue

        def exec_sub(m: re.Match) -> str:
            rel = m.group(1)
            return f"{runner(skill_dir / rel)} {base}/{rel} "
        line = re.sub(rf"{re.escape(CLI)} exec {re.escape(name)} (scripts/[\w./-]+) -- ?", exec_sub, line)
        line = re.sub(rf"{re.escape(CLI)} read {re.escape(name)} ([\w./-]+)", rf"cat {base}/\1", line)
        line = re.sub(rf"{re.escape(CLI)} path {re.escape(name)} ([\w./<>-]+)", rf"{base}/\1", line)
        for cli, ver in PINNED_CLIS.items():
            line = re.sub(rf"npx (--yes|-y) {re.escape(cli)}(?=[\s`])", rf"npx \1 {cli}@{ver}", line)
        out.append(line)
    return "\n".join(out).rstrip("\n") + "\n"


def frontmatter(stub: str) -> str:
    """Upstream frontmatter, with the description cut down to lookups (it decides when the skill
    is picked): drops "돌쇠에서는 … 진행한다/준비한다" and action words like 찜·채팅·대량 수집."""
    m = re.match(r"^---\n(.*?)\n---\n", stub, re.S)
    if not m:
        return ""
    fm = m.group(0)

    def clean(d: re.Match) -> str:
        text = re.sub(r"\s*돌쇠에서는[^.]*\.", "", d.group(2))
        text = re.sub(r"(,\s*)?(찜|채팅|대량 수집|AI TOON export)(?=[,\s를])", "", text)
        text = re.sub(r"\s{2,}", " ", text).replace(" ,", ",").strip()
        text = re.sub(r"하고,$", "한다.", text)
        return f"{d.group(1)}{text}" + ("" if "조회 전용" in text else " (조회 전용)")
    return re.sub(r"^(description:\s*)(.+)$", clean, fm, count=1, flags=re.M)


def vendor(src: Path, commit: str) -> list[str]:
    cli_skills = src / "packages" / "k-skill-cli" / "skills"
    snaps = src / "packages" / "k-skill-cli" / "test" / "snapshots"
    report = []
    for name in SKILLS:
        stub = (src / name / "SKILL.md").read_text(encoding="utf-8")
        generic = snaps / f"{name}.generic.md"
        if not generic.is_file():
            report.append(f"SKIP {name}: no generic instructions at {commit}")
            continue
        dst = HERE / name
        if dst.exists():
            shutil.rmtree(dst)
        dst.mkdir(parents=True)
        for sub in ("scripts", "references"):
            if (cli_skills / name / sub).is_dir():
                shutil.copytree(cli_skills / name / sub, dst / sub,
                                ignore=shutil.ignore_patterns("__pycache__", "*.pyc", "*.lock"))
        body = rewrite(generic.read_text(encoding="utf-8"), name, dst)
        header = (f"<!-- vendored from NomaDamas/k-skill@{commit} (MIT) by dotfiles/search/k-skill/sync.py — "
                  f"edit there, not here -->\n\n" + LOCAL_RULES)
        (dst / "SKILL.md").write_text(frontmatter(stub) + "\n" + header + body, encoding="utf-8", newline="\n")
        left = (dst / "SKILL.md").read_text(encoding="utf-8").count("@nomadamas/k-skill")
        report.append(f"{'OK  ' if not left else 'WARN'} {name}" + (f": {left} CLI calls left" if left else ""))
    shutil.copy2(src / "LICENSE", HERE / "LICENSE")
    (HERE / "COMMIT").write_text(commit + "\n", encoding="utf-8")
    return report


def main() -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--commit", default=COMMIT)
    ap.add_argument("--src", help="existing clone (checked out at --commit)")
    a = ap.parse_args()
    src = Path(a.src).resolve() if a.src else fetch(a.commit)
    for line in vendor(src, a.commit):
        print(line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
