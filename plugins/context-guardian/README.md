# context-guardian

Cursor plugin that keeps a repository's agent-facing context (`AGENTS.md`, `.cursor/rules/`, skills) in sync with reality, automatically, without asking anything of the developer.

Repo-level agent guide: [`../../AGENTS.md`](../../AGENTS.md).

## What this plugin provides

- A `sessionStart` hook that silently checks context health and, only when something is actually stale (missing `AGENTS.md`, undocumented new top-level structure, broken doc links), injects a quiet note into the agent's context - never shown to the user, never a question.
- A `stop` hook that, at most once per conversation, notices when the turn just finished introduced drift and asks the agent to self-reconcile before truly stopping.
- A `context-guardian` skill that does the actual reconciliation: updates `AGENTS.md`, trims bloated always-on rules, fixes broken links, fixes malformed skills - minimal diffs only.
- A generic, deterministic detector (`scripts/scan_context_health.py`) with no LLM calls, so the "always watching" part costs no tokens and no latency.

## Install locally

1. Open Cursor Customize.
2. Add local plugin path: `plugins/context-guardian` (or the path where you copied this plugin into another repo).
3. Enable the plugin in workspace scope.

## Included components

- `.cursor-plugin/plugin.json` - plugin manifest
- `skills/context-guardian/SKILL.md` - the reconciliation skill
- `hooks/hooks.json` - hook wiring (`sessionStart`, `stop`)
- `hooks/run-guardian.sh` - self-locating launcher
- `scripts/scan_context_health.py` - detector + state/report/snapshot CLI
- `DESIGN.md` - design rationale

## Try it manually

```bash
python3 plugins/context-guardian/scripts/scan_context_health.py report
```

Prints current findings without touching anything. Run the skill (`/context-guardian` or just ask the agent to "optimize this repo for agents") to fix them, then:

```bash
python3 plugins/context-guardian/scripts/scan_context_health.py snapshot
```

to record the new baseline.

## Tuning / disabling

Drop an optional `.cursor/context-guardian.config.json` in the target repo:

```json
{
  "enabled": true,
  "debounce_hours": 24
}
```

Set `"enabled": false` to fully silence both hooks without uninstalling the plugin.

## Run regression tests

```bash
python3 plugins/context-guardian/scripts/test_scan_context_health.py
```
