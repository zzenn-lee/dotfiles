"""Shared helpers for the harness: paths, run state, delta/spec parsing, checks, log header.

Standard library only. Works on macOS, Linux and Windows.
"""
from __future__ import annotations

import datetime as _dt
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
from pathlib import Path

HUMAN = "사람"
CANT_RUN_CODES = {126, 127, 9009}  # not executable / not found (posix) / not found (cmd.exe)
CHECK_TIMEOUT = 300
SIG_MAX = 120


def use_utf8() -> None:
    for stream in (sys.stdout, sys.stderr):
        try:
            stream.reconfigure(encoding="utf-8")
        except Exception:
            pass


def today() -> str:
    return _dt.date.today().isoformat()


# ---------- paths ----------

def project_root(start: str | None = None) -> Path:
    """Git top level of `start` (default: cwd), else $CLAUDE_PROJECT_DIR, else `start`.

    The git top level comes first so a git worktree is its own project root.
    """
    base = Path(start or os.getcwd()).resolve()
    try:
        out = subprocess.run(["git", "rev-parse", "--show-toplevel"], cwd=base, capture_output=True,
                             text=True, encoding="utf-8", errors="replace", timeout=10)
        if out.returncode == 0 and out.stdout.strip():
            return Path(out.stdout.strip()).resolve()
    except Exception:
        pass
    env = os.environ.get("CLAUDE_PROJECT_DIR")
    return Path(env).resolve() if env else base


def run_path(root: Path) -> Path:
    return root / ".claude" / "run.json"


def changes_dir(root: Path) -> Path:
    return root / "docs" / "changes"


def specs_dir(root: Path) -> Path:
    return root / "docs" / "specs"


def change_dir(root: Path, name: str) -> Path:
    return changes_dir(root) / name


def active_changes(root: Path) -> list[str]:
    d = changes_dir(root)
    if not d.is_dir():
        return []
    return sorted(p.name for p in d.iterdir() if p.is_dir() and p.name != "archive")


def rel(root: Path, path: str | Path) -> str:
    """Project-relative, forward-slash, case-folded on Windows."""
    p = Path(path)
    if not p.is_absolute():
        p = root / p
    try:
        r = p.resolve().relative_to(root.resolve()).as_posix()
    except ValueError:
        r = p.resolve().as_posix()
    return r.lower() if os.name == "nt" else r  # not normcase: it would turn / into \\


# ---------- json io ----------

def read_text(path: Path) -> str:
    return path.read_text(encoding="utf-8-sig")


def write_text_atomic(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=str(path.parent), prefix=".tmp-", suffix=path.suffix)
    with os.fdopen(fd, "w", encoding="utf-8", newline="\n") as f:
        f.write(text)
    os.replace(tmp, path)


def load_run(root: Path) -> dict | None:
    p = run_path(root)
    if not p.is_file():
        return None
    try:
        return json.loads(read_text(p))
    except Exception:
        return None


def save_run(root: Path, run: dict) -> None:
    write_text_atomic(run_path(root), json.dumps(run, ensure_ascii=False, indent=2) + "\n")


def file_hash(path: Path) -> str:
    if not path.is_file():
        return "missing"
    data = path.read_bytes().replace(b"\r\n", b"\n")
    return hashlib.sha256(data).hexdigest()[:16]


def text_hash(text: str, n: int = 6) -> str:
    norm = "\n".join(line.rstrip() for line in text.strip().splitlines())
    return hashlib.sha256(norm.encode("utf-8")).hexdigest()[:n]


# ---------- delta / spec parsing ----------

REQ_HEAD = re.compile(r"^###\s+(R-\d{3,})\s+(.*?)\s*$")
SCEN_HEAD = re.compile(r"^####\s+(S\d+)\b\s*(.*)$")
CHECK_LINE = re.compile(r"^\s*-\s*확인\s*:\s*(.+?)\s*$")
BASE_TAG = re.compile(r"\s+기준\s*:\s*([0-9a-f]{4,})")
SECTION = re.compile(r"^##\s+(ADDED|MODIFIED|REMOVED|잠금)\b")


def _check_value(raw: str) -> str:
    raw = raw.strip()
    m = re.match(r"^`(.+)`", raw)
    if m:
        return m.group(1).strip()
    return HUMAN if raw.startswith(HUMAN) else raw


def parse_delta(text: str) -> dict:
    """Return {area, added:[req], modified:[req], removed:[req], locks:[path], red_exempt:{scen_id}}.

    req = {id, title, base, block(lines incl. heading), scenarios:[{id, title, check}]}
    """
    out = {"area": "", "added": [], "modified": [], "removed": [], "locks": [], "red_exempt": set(),
           "orphan_checks": []}
    section = None
    req = None
    scen = None
    for line in text.splitlines():
        m = re.match(r"^\s*영역\s*:\s*(\S+)", line)
        if m and not out["area"]:
            out["area"] = m.group(1)
            continue
        m = SECTION.match(line)
        if m:
            section = m.group(1)
            req = scen = None
            continue
        if section == "잠금":
            m = re.match(r"^\s*-\s*RED\s*면제\s*:\s*(.+)$", line)
            if m:
                ids = re.split(r"\s[—–-]\s|\s+이유", m.group(1))[0]
                for sid in re.findall(r"(?:R-\d{3,}/)?S\d+", ids):
                    out["red_exempt"].add(sid)
                continue
            m = re.match(r"^\s*-\s*`?([^`\s(]+)`?", line)
            if m and ("/" in m.group(1) or "." in m.group(1)):
                out["locks"].append(m.group(1))
            continue
        if section not in ("ADDED", "MODIFIED", "REMOVED"):
            continue
        m = REQ_HEAD.match(line)
        if m:
            title = m.group(2)
            base = None
            bm = BASE_TAG.search(title)
            if bm:
                base = bm.group(1)
                title = title[:bm.start()].strip()
            title = re.split(r"\s+·\s+이유\s*:", title)[0].strip()
            req = {"id": m.group(1), "title": title, "base": base,
                   "block": [f"### {m.group(1)} {title}"], "scenarios": []}
            out[section.lower()].append(req)
            scen = None
            continue
        if req is None:
            continue
        req["block"].append(line)
        m = SCEN_HEAD.match(line)
        if m:
            scen = {"id": m.group(1), "title": m.group(2).strip(), "check": None}
            req["scenarios"].append(scen)
            continue
        m = CHECK_LINE.match(line)
        if m:
            if scen is not None:
                scen["check"] = _check_value(m.group(1))
            else:
                out["orphan_checks"].append(req["id"])
    for key in ("added", "modified", "removed"):
        for r in out[key]:
            while r["block"] and not r["block"][-1].strip():
                r["block"].pop()
    return out


def delta_scenarios(delta: dict) -> list[dict]:
    """Scenarios that this change must make pass: ADDED + MODIFIED."""
    res = []
    for kind in ("added", "modified"):
        for r in delta[kind]:
            for s in r["scenarios"]:
                res.append({"key": f"{r['id']}/{s['id']}", "req": r["id"], "kind": kind,
                            "check": s["check"], "title": s["title"]})
    return res


def spec_blocks(text: str) -> dict:
    """Map R-ID -> (start, end) line indexes of its block in a spec file (end exclusive)."""
    lines = text.splitlines()
    blocks = {}
    cur = None
    for i, line in enumerate(lines):
        m = REQ_HEAD.match(line)
        if m or line.startswith("## ") or line.startswith("# "):
            if cur:
                blocks[cur[0]] = (cur[1], i)
                cur = None
        if m:
            cur = (m.group(1), i)
    if cur:
        blocks[cur[0]] = (cur[1], len(lines))
    return blocks


def spec_files(root: Path) -> list[Path]:
    d = specs_dir(root)
    return sorted(d.glob("**/*.md")) if d.is_dir() else []


def find_requirement(root: Path, rid: str) -> tuple[Path, list[str], tuple[int, int]] | None:
    for f in spec_files(root):
        lines = read_text(f).splitlines()
        b = spec_blocks("\n".join(lines))
        if rid in b:
            return f, lines, b[rid]
    return None


def fingerprint(root: Path, rid: str) -> str | None:
    found = find_requirement(root, rid)
    if not found:
        return None
    _, lines, (s, e) = found
    return text_hash("\n".join(lines[s:e]))


def all_spec_checks(root: Path) -> list[dict]:
    res = []
    for f in spec_files(root):
        rid = None
        sid = None
        for line in read_text(f).splitlines():
            m = REQ_HEAD.match(line)
            if m:
                rid, sid = m.group(1), None
                continue
            m = SCEN_HEAD.match(line)
            if m and rid:
                sid = m.group(1)
                continue
            m = CHECK_LINE.match(line)
            if m and rid and sid:
                res.append({"key": f"{rid}/{sid}", "check": _check_value(m.group(1)), "file": f.name})
    return res


def used_ids(root: Path) -> set[int]:
    nums = set()
    paths = list(spec_files(root))
    cd = changes_dir(root)
    if cd.is_dir():
        paths += list(cd.glob("*/delta.md")) + list(cd.glob("archive/*/delta.md"))
    for p in paths:
        for m in re.finditer(r"\bR-(\d{3,})\b", read_text(p)):
            nums.add(int(m.group(1)))
    return nums


def next_id(root: Path, extra: set[int] | None = None) -> str:
    nums = used_ids(root) | (extra or set())
    return f"R-{(max(nums) + 1) if nums else 1:03d}"


# ---------- running checks ----------

_SIG_PATH = re.compile(r"(?:[A-Za-z]:)?(?:[\\/][\w.\-]+){2,}")
_SIG_HEX = re.compile(r"\b0x[0-9a-fA-F]+\b|\b[0-9a-f]{8,}\b")
_SIG_NUM = re.compile(r"\d+")
_SIG_SUMMARY = re.compile(r"^(FAILED \(|OK\b|Ran \d+ tests?|=+ .*\b(failed|passed|error)|-{5,}|_{5,}|short test summary)",
                          re.IGNORECASE)
_SIG_DETAIL = re.compile(r"^(FAIL|ERROR):|^E\s+\S|^FAILED \S+::|(Error|Exception|assert)\b.*?:|\bfailed\b|\berror\b",
                         re.IGNORECASE)


def _norm_sig(line: str) -> str:
    line = _SIG_PATH.sub("<path>", line)
    line = _SIG_HEX.sub("<hex>", line)
    line = _SIG_NUM.sub("#", line)
    return re.sub(r"\s+", " ", line).strip()


def signature(text: str) -> str:
    """Short, stable description of a failure: the first failing test id and the first error
    detail line (unittest / pytest / plain), with numbers, paths and hex masked. Summary lines
    such as 'FAILED (failures=1)' are skipped so different failures don't look the same."""
    lines = [l.strip() for l in text.strip().splitlines() if l.strip()]
    if not lines:
        return "(출력 없음)"
    picked = []
    for l in lines:
        if _SIG_SUMMARY.match(l) or l.startswith("Traceback"):
            continue
        if _SIG_DETAIL.search(l) and l not in picked:
            picked.append(l)
        if len(picked) == 2:
            break
    if not picked:
        picked = [next((l for l in reversed(lines) if not _SIG_SUMMARY.match(l)), lines[-1])]
    return " | ".join(_norm_sig(l) for l in picked)[:SIG_MAX]


def _kill_tree(proc: subprocess.Popen) -> None:
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True, timeout=30)
        else:
            os.killpg(proc.pid, 9)
    except Exception:
        try:
            proc.kill()
        except Exception:
            pass


def run_check(cmd: str, root: Path, timeout: int = CHECK_TIMEOUT) -> dict:
    """Run one check command. status PASS / FAIL / ERROR (could not run, or timed out).

    Output goes to temp files, not pipes, and a timeout kills the whole process tree, so a game or
    test runner that keeps children alive cannot hang check.py (notably on Windows)."""
    with tempfile.TemporaryFile() as out_f, tempfile.TemporaryFile() as err_f:
        kw = {"start_new_session": True} if os.name != "nt" else \
             {"creationflags": getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0)}
        try:
            proc = subprocess.Popen(cmd, shell=True, cwd=root, stdout=out_f, stderr=err_f,
                                    stdin=subprocess.DEVNULL, **kw)
        except Exception as e:  # pragma: no cover - platform specific
            return {"status": "ERROR", "code": None, "sig": _norm_sig(str(e))[:SIG_MAX], "output": str(e)}
        try:
            code = proc.wait(timeout=timeout)
        except subprocess.TimeoutExpired:
            _kill_tree(proc)
            try:
                proc.wait(timeout=10)
            except Exception:
                pass
            return {"status": "ERROR", "code": None, "sig": f"시간 초과 ({timeout}s)", "output": ""}
        out_f.seek(0)
        err_f.seek(0)
        out = out_f.read().decode("utf-8", "replace")
        err = err_f.read().decode("utf-8", "replace")
    if code == 0:
        return {"status": "PASS", "code": 0, "sig": "", "output": out + err}
    status = "ERROR" if code in CANT_RUN_CODES else "FAIL"
    return {"status": status, "code": code, "sig": signature(err + "\n" + out), "output": out + err}


# ---------- log.md ----------

ENTRY_HEAD = re.compile(r"^##\s+#(\d+)\b")


def log_entries(text: str) -> list[int]:
    return [int(m.group(1)) for m in (ENTRY_HEAD.match(l) for l in text.splitlines()) if m]


def last_next_line(text: str) -> str:
    nxt = "-"
    for line in text.splitlines():
        m = re.match(r"^N\s*:\s*(.+)$", line.strip())
        if m:
            nxt = m.group(1).strip()
    return nxt


def run_status(run: dict) -> str:
    sc = run.get("scenarios", {})
    if run.get("phase") == "done":
        return "DONE"
    if any(v["status"] == "ERROR" or v.get("count", 0) >= 3 for v in sc.values()):
        return "BLOCKED"
    if sc and all(v["status"] in ("PASS", "OK") for v in sc.values()):
        return "PASS"
    if any(v["status"] == "FAIL" for v in sc.values()):
        return "RETRY"
    return "WIP"


def scenario_summary(run: dict) -> str:
    parts = []
    for key, v in run.get("scenarios", {}).items():
        st = v["status"]
        if st == "FAIL":
            parts.append(f"{key} FAIL({v.get('count', 1)})")
        elif st == "HUMAN":
            parts.append(f"{key} 사람 대기")
        elif st == "OK":
            parts.append(f"{key} OK(사람)")
        else:
            parts.append(f"{key} {st}")
    return " · ".join(parts) or "-"


def write_log_header(root: Path, run: dict) -> None:
    log = change_dir(root, run["change"]) / "log.md"
    text = read_text(log) if log.is_file() else ""
    lines = text.splitlines()
    first = next((i for i, l in enumerate(lines) if ENTRY_HEAD.match(l)), len(lines))
    body = lines[first:]
    header = [
        f"# log · {run['change']}",
        f"status: {run_status(run)} · iter: {run.get('iter', 0)}/{run.get('cap', 10)} · updated: {today()}",
        scenario_summary(run),
        f"next: {'-' if run.get('phase') == 'done' else last_next_line(text)}",
        f"blocker: {'-' if run.get('phase') == 'done' else (run.get('reason') or '-')}",
        "",
    ]
    write_text_atomic(log, "\n".join(header + body).rstrip("\n") + "\n")


# ---------- git ----------

def git(root: Path, *args: str, timeout: int = 30) -> subprocess.CompletedProcess:
    return subprocess.run(["git", "-c", "core.quotePath=false", *args], cwd=root, capture_output=True,
                          text=True, encoding="utf-8", errors="replace", timeout=timeout)


def is_linked_worktree(root: Path) -> bool:
    try:
        a = git(root, "rev-parse", "--git-dir").stdout.strip()
        b = git(root, "rev-parse", "--git-common-dir").stdout.strip()
        return bool(a) and Path(root, a).resolve() != Path(root, b).resolve()
    except Exception:
        return False


def diff_fingerprint(root: Path, change: str) -> str:
    """Hash of the working tree changes, ignoring the harness' own bookkeeping files."""
    ignore = (f"docs/changes/{change}/log.md", f"docs/changes/{change}/logs/", ".claude/run.json")
    try:
        st = git(root, "status", "--porcelain=v1", "-z", "-uall")
        if st.returncode != 0:
            return "no-git"
        items = st.stdout.split("\0")
        names = []
        i = 0
        while i < len(items):
            entry = items[i]
            i += 1
            if len(entry) < 4:
                continue
            code, path = entry[:2], entry[3:]
            if "R" in code or "C" in code:
                i += 1  # the next field is the rename source
            if any(path == x or path.startswith(x) for x in ignore):
                continue
            names.append(path)
        h = hashlib.sha256()
        for n in sorted(names):
            h.update(n.encode("utf-8"))
            f = root / n
            if f.is_file():
                h.update(f.read_bytes())
        return h.hexdigest()[:16]
    except Exception:
        return "no-git"


def read_hook_input() -> dict:
    """Hook payload from stdin, decoded as UTF-8 regardless of the console code page."""
    try:
        raw = sys.stdin.buffer.read().decode("utf-8", "replace")
        return json.loads(raw or "{}")
    except Exception:
        return {}
