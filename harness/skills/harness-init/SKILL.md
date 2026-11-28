---
name: harness-init
description: Run only when the user types /harness-init — fills in a freshly installed harness (after dotfiles/harness/init.py): project name and commands in CLAUDE.md, and a first architecture.md draft for existing code.
disable-model-invocation: true
---

# harness-init

`init.py` already copied the files. This fills them in. Never overwrite something the user wrote.

## Steps

1. Check the install: `.claude/harness/check.py`, `docs/specs/`, `docs/changes/archive/`, `ref/INDEX.md`
   exist. If not, tell the user to run `python3 <dotfiles>/harness/init.py` (Windows `py -3 …`) first.
2. Look at the repo (README, build files, top-level folders) and guess the project name, run command
   and test command. Ask once, showing your guesses: "이름 / 실행 명령 / 테스트 명령 이대로 할까요?"
3. Replace the `{{…}}` placeholders in CLAUDE.md. Keep everything else in CLAUDE.md as it is.
4. `docs/architecture.md`:
   - New project (no source yet): leave the template.
   - Existing code: fill the required sections — 목적, 시작점, 코드 지도 (one line per top-level
     folder or module: path – responsibility – depends on), 불변 규칙 (only rules you can see in
     the code or its config) — and leave the optional ones empty. ≤ 150 lines.
5. Leave `docs/specs/` empty. Requirements enter specs only through changes; when a change first
   touches existing behavior it adds that behavior as ADDED with "기존 동작" in its text.
6. Reply with what was filled, and the next step: "새 기능은 말로 하거나 /change-new 이름".
