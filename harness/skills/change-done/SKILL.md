---
name: change-done
description: Use when a change's loop has passed every scenario and the user wants it finished — merges the change's delta into docs/specs, archives the change and makes one commit. E.g. "/change-done", "반영해", "끝내자".
argument-hint: "[변경이름]"
---

# change-done

Finish one change: verify → merge delta into specs → architecture if needed → final log entry →
archive → one commit (→ merge the worktree branch if it ran in one).

`PY` = `python3` (macOS/Linux) or `py -3` (Windows). Run from the project root.

## Steps

1. Change = argument, else the one in `.claude/run.json`.
2. `PY .claude/harness/check.py done <이름>` — refuses unless every scenario is PASS / OK(사람), then
   runs every check in docs/specs plus this change (whole-project regression), checks `기준:` for
   MODIFIED/REMOVED, renumbers clashing IDs and merges the delta into `docs/specs/<영역>.md`.
   - Exit 2 / 1 → relay the failing lines and stop. A `기준` mismatch means another change touched
     that requirement first: show both versions and ask how to reconcile.
3. If proposal.md says `구조 변경: 예`, update `docs/architecture.md` (code map, invariants, entry
   points only — see its comments). Otherwise leave it.
4. Append the last log entry:
   ```
   ## #<n> · - · DONE · YYYY-MM-DD
   A: <one-line summary of what the change delivered>
   ```
5. `PY .claude/harness/check.py archive <이름>` — moves the folder to `docs/changes/archive/<date>-<이름>/`
   and clears the loop state.
6. Commit: show `git status --short`. Sort the paths into this change's work (code, tests,
   docs/specs, docs/changes/archive/<date>-<이름>, ref cards it touched, architecture.md) and the
   rest (other changes' work, harness updates, unrelated edits). Ask "커밋할까요?" and name the
   other paths you will leave out. On yes, `git add -- <this change's paths>` then
   `git commit -m "change: <이름> (<R-IDs>)" -m "<proposal 의 왜>"`. Never push — the user pushes.
7. If this ran in a worktree (`.claude/worktrees/<이름>` path, branch `change/<이름>`):
   `PY .claude/harness/check.py finish-worktree <이름>` and relay its cleanup instructions.

## Reply

Three lines: what the change added, which spec file and IDs changed, the commit (or why not).
