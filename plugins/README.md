# plugins

Self-contained Cursor plugin bundles. The active plugin is `jj-solo-ops`.

**Agents:** see [`../AGENTS.md`](../AGENTS.md) for routing — do not duplicate plugin guidance here.

## Current plugin

| Plugin | Path | Purpose |
|--------|------|---------|
| jj-solo-ops | `plugins/jj-solo-ops/` | Jujutsu solo workflow skills + destructive-git shell guard |

## Add another plugin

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
