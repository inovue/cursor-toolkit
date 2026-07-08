---
name: jj-daily-stack
description: Run day-to-day jj stack workflow. Use for splitting mixed changes, shaping commit boundaries, rebasing stacks, and keeping solo history readable.
disable-model-invocation: true
---

Use this loop during implementation work. Reached via `/jj-router`, not auto-triggered directly.

## Steps

1. Start from clear base:
   - `jj new trunk()` or `jj new @-`
2. Keep changes small:
   - `jj commit -m "..."`
3. Fix mixed commits early:
   - `jj split`
   - `jj squash`
   - `jj absorb`
4. Before sharing:
   - `jj diff`
   - `jj log`
   - `jj rebase` if stack order drifted
5. On mistakes:
   - first `jj undo`
   - then `jj op log` + `jj op restore <op>`

Completion criteria:
- each commit has one intent
- history is readable without extra explanation

