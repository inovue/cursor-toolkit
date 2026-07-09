# plugins

Self-contained Cursor plugin bundles. Each plugin is a distributable unit (skills, hooks, scripts, etc.).

**Agents:** see [`../AGENTS.md`](../AGENTS.md) for routing — do not duplicate plugin guidance here.

## Current plugins

| Plugin | Path | Purpose |
|--------|------|---------|
| jj-solo-ops | `plugins/jj-solo-ops/` | Jujutsu solo workflow skills + destructive-git shell guard |
| context-guardian | `plugins/context-guardian/` | Keeps AGENTS.md / rules / skills in sync with the repo automatically via sessionStart/stop hooks |

## Add a plugin

Follow [`../docs/add-a-plugin.md`](../docs/add-a-plugin.md).

Minimum layout:

```text
plugins/<plugin-name>/
  .cursor-plugin/plugin.json
  README.md
  skills/          # if the plugin has skills
  hooks/           # if the plugin has hooks
  scripts/         # if the plugin has scripts
```

Only create directories the plugin actually uses.
