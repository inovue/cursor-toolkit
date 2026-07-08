# jj-solo-ops

Cursor plugin for practical solo development with Jujutsu (`jj`).

## What this plugin provides

- Skill router for `jj` workflows (`jj-router` -> bootstrap / daily / publish / recover)
- A `beforeShellExecution` hook that blocks a curated set of destructive Git
  commands and asks for confirmation on risky-but-sometimes-legitimate ones

## Why this shape

- Keep each skill narrow and predictable
- Let the router decide which specialized skill to invoke — the 4 leaf
  skills set `disable-model-invocation: true` so they never compete with the
  router (or each other) for the same trigger phrases
- Use the hook only for deterministic guardrails; business logic stays in skills
- Default to a single profile (Balanced: rewrite personal branches freely,
  never touch trunk) instead of asking the user to choose up front every
  time — see `skills/jj-bootstrap/SKILL.md`

## Install locally

1. Open Cursor Customize.
2. Add local plugin path: `.cursor-plugins/jj-solo-ops`
3. Enable the plugin in workspace scope.

## Included components

- `.cursor-plugin/plugin.json` — plugin manifest
- `skills/*/SKILL.md` — router + 4 focused skills
- `hooks/hooks.json` — hook wiring
- `hooks/run-guard.sh` — self-locating launcher (see DESIGN.md "Path resolution")
- `scripts/block-dangerous-git.py` — the actual guard logic
- `scripts/test_block_dangerous_git.py` — regression test, run directly with
  `python3 scripts/test_block_dangerous_git.py`

## Verifying the guard yourself

Run the regression suite (no Cursor required):

```bash
python3 .cursor-plugins/jj-solo-ops/scripts/test_block_dangerous_git.py
```

This exercises the exact JSON stdin contract the hook uses, including
edge cases (missing `jj`, malformed JSON, obfuscated commands, quoted
false-positive candidates). All cases must pass before trusting the guard.

## Known limitations (read before relying on this for safety)

This is a best-effort guardrail, not a sandbox. Specifically:

- **Not adversarial-proof.** It defends against common mistakes (fat-fingered
  `git reset --hard`, accidental `--force`), not a deliberately evasive agent.
- **Windows-native shells are not supported.** The hook launcher is POSIX
  `sh`; on native `cmd.exe`/PowerShell (outside WSL/Git Bash) it will fail to
  spawn and the guard silently does nothing (fails open — commands still run,
  just unguarded).
- **Shell aliases and functions are invisible.** If `git` is aliased to
  something else in your interactive shell, detection based on the literal
  command string can't see through that.
- **There is no "ask" tier, on purpose.** Cursor's `beforeShellExecution`
  hooks document `permission: "ask"` as supported, but as of 2026-07 this is
  a confirmed, unfixed Cursor bug across multiple forum reports — `ask` (and
  `allow`) are no-ops that let the command run regardless; only `deny`
  actually blocks. A guard that *appears* to ask for confirmation while the
  destructive command silently runs anyway is worse than no guard at all, so
  every command below resolves to either a hard `deny` or an `allow` with an
  informational notice — never a fake gate. See `DESIGN.md` for sources and
  the revisit condition if Cursor fixes this.
- **Force-push trunk-detection is heuristic, not repo-aware.** The hook only
  sees the literal command string (no git state), so it classifies by the
  branch name argument: an explicit non-trunk branch (e.g.
  `git push -f origin my-feature`) is allowed with a notice; anything naming
  `main`/`master` (edit `TRUNK_BRANCH_NAMES` in the script if yours differs),
  or omitting the branch entirely (ambiguous), is denied as a safe default.
- **Coverage is curated, not exhaustive.** Hard-blocked always: `reset
  --hard`, `checkout --force`/`-f`, `clean -f*`, `rm -rf` targeting
  `.git`/`.jj`, `push --mirror`, `filter-branch`/`filter-repo`, `reflog
  expire --expire=now`, and force-push variants that target (or might
  target) trunk. Allowed-with-notice: force-push to an explicitly-named
  non-trunk branch, `branch -D` (generally recoverable via `jj op log`/`jj
  undo` in colocated repos). Anything else destructive that isn't in this
  list is not covered.
- **This guards Git, not jj.** jj's own operation log (`jj op log` / `jj
  undo` / `jj op restore`) is the primary, repo-native safety net and covers
  far more than this hook ever will — this guard exists only as a backstop
  for the narrower case of a raw Git command bypassing jj (e.g. an agent
  reaching for `git` out of habit). Don't treat the hook as the safety net;
  treat jj's operation log as that.
- **`jj` absence is handled, not fixed.** If `jj` isn't installed, blocked
  commands get a `git reflog`-based recovery hint instead of `jj undo`
  guidance, and the `jj-bootstrap` skill checks `jj version` first and stops
  with an install link if missing. The guard does not install `jj` for you.

## Design decisions and their rationale

See `DESIGN.md`.
