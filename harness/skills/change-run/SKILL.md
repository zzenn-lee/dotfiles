---
name: change-run
description: Use to implement a change in docs/changes/<이름>/ in a test-driven loop, or to resume a stopped loop — e.g. "/change-run", "/change-run 엔진연동", "이어서 해", after the user approves a change from /change-new.
argument-hint: "[변경이름]"
---

# change-run

Implement one change in iterations. Each iteration: one task → run checks → one log entry → end
the turn. The Stop hook (change_gate) decides whether the next iteration starts; check.py is the
only judge of pass/fail.

`PY` = `python3` (macOS/Linux) or `py -3` (Windows). Run from the project root.

## Start or resume

1. Pick the change: the argument, else the one in `.claude/run.json`, else the only folder in
   `docs/changes/` (not archive). If several and none given, ask which.
2. `PY .claude/harness/check.py start <이름>`
   - "다른 변경 루프 중" → this folder already runs another change. Run
     `PY .claude/harness/check.py worktree <이름>`, relay its instructions verbatim, and stop.
   - "RED 아님" / "실행할 수 없어요" → relay it and stop; do not edit tests or checks to get past it.
   - Resuming after a stop: first relay why it stopped (`check.py status`) and what the user said.

## One iteration

1. Read `tasks.md`, the last entries of `log.md`, and `delta.md`. Pick the first unchecked task,
   or the failing scenario named by the hook.
2. Implement that one task. Stay inside the proposal's scope.
3. `PY .claude/harness/check.py run <scenario keys you worked on, e.g. R-001/S1>` — runs every
   machine check of this change (regression) and records it. Only the named scenarios count toward
   "same failure 3 times", so name exactly the ones this task targets.
4. Append exactly one entry to `docs/changes/<이름>/log.md` (never edit the header or old entries):

   ```
   ## #<iter> · R-001/S1 · PASS|RETRY|BLOCKED|WIP · YYYY-MM-DD
   A: <what you did, one line>
   O: <check result: PASS, or the one failing line; if check.py saved logs/…, its path>
   R: <why it passed / failed>
   N: <next step>
   ```
   `<iter>` = the iter check.py printed. Each line ≤ 120 chars. No pasted output, diffs, code,
   narration or restated spec. A decision that must outlive the change goes into a `D:` line.
5. Tick the task in `tasks.md` when its scenarios pass.
6. End the turn. Do not start the next task yourself — the hook does it.

## Human checks

When the hook reports that machine checks pass and `사람` scenarios wait: tell the user exactly what
to look at (from the scenario's WHEN/THEN) and how to run it. Record their answer with
`PY .claude/harness/check.py human R-001/S2 ok` (or `fail "<what was wrong>"`) and add a log entry
with status `OK(사람)` or `RETRY`. When everything passes, offer `/change-done`.

## When it stops

Relay the reason in plain words (same failure 3 times, cap reached, a locked file changed, a check
cannot run, no progress) with the last log entry, and ask how to proceed. To continue, the user
answers and runs `/change-run` again (raise the cap with `check.py start <이름> --cap 20`).
If a locked file (delta.md, a locked test, harness code) changed, only the person can accept it:
they review the diff and run `python3 .claude/harness/check.py start <이름> --relock` in their own
terminal — you cannot run it. To stop a running loop on request: `check.py pause`.

## Rules

- Never change a `확인:` command, a locked test, or delta.md to make a check pass. If one is wrong,
  stop and ask; after the user approves an edit, `/change-run` re-locks it.
- Pass/fail comes only from `check.py run` exit codes. Never write PASS without it.
- Do not touch `docs/specs/` (merged by /change-done) or `.claude/run.json`.
- Do not commit; /change-done makes one commit for the whole change.
