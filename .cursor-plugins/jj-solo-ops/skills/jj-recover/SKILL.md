---
name: jj-recover
description: Recover quickly from jj or mixed git/jj mistakes. Use when history or refs look wrong, after failed rebases, or when user fears losing work.
disable-model-invocation: true
---

Recover in escalating order. Prefer smallest safe move first. Reached via `/jj-router`, not auto-triggered directly.

## Steps

1. Inspect current state:
   - `jj st`
   - `jj log`
2. Undo last risky step:
   - `jj undo`
3. If still wrong:
   - inspect operations with `jj op log`
   - restore with `jj op restore <op>`
4. If a specific change evolved badly:
   - inspect `jj evolog <rev>`
5. In colocated repos after mutating Git commands:
   - run `jj st` and verify imported ref changes before further edits

Known quirk: `jj absorb` deliberately skips ambiguous lines (multiple candidate parent commits touched the same line) rather than guessing — if a change didn't absorb where expected, that's why; squash/rebase it manually instead of assuming a bug.

Completion criteria:
- repo state matches intended branch/bookmark topology
- user can explain which operation was reverted/restored

