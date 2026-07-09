# jj-solo-ops

Cursor plugin for practical solo development with Jujutsu (`jj`).

Repo-level agent guide: [`../../AGENTS.md`](../../AGENTS.md).

## What this plugin provides

- Skill router for `jj` workflows (`jj-router` -> bootstrap / daily / publish / recover)
- A `beforeShellExecution` hook that blocks a curated set of destructive Git commands and surfaces safety notices where needed

## Install locally

1. Open Cursor Customize.
2. Add local plugin path: `plugins/jj-solo-ops`
3. Enable the plugin in workspace scope.

## Included components

- `.cursor-plugin/plugin.json` - plugin manifest
- `skills/*/SKILL.md` - router + 4 focused skills
- `hooks/hooks.json` - hook wiring
- `hooks/run-guard.sh` - self-locating launcher
- `scripts/block-dangerous-git.py` - guard logic
- `scripts/test_block_dangerous_git.py` - regression tests
- `DESIGN.md` - design rationale and verification notes

## Verify guard behavior

```bash
python3 plugins/jj-solo-ops/scripts/test_block_dangerous_git.py
```
