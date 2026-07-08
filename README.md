# cursor-toolkit

Cursor Marketplace plugin repository for iterative plugin and skill development.

## Repository layout

This repository follows a `plugin-template`-style multi-plugin setup:

- `.cursor-plugin/marketplace.json`: marketplace metadata + plugin list
- `plugins/`: recommended location for new plugins
- `docs/`: operational docs (how to add plugins, conventions)
- `scripts/`: validation and maintenance scripts

Current active plugin implementation:

- `plugins/jj-solo-ops`

## Add another plugin

Use `docs/add-a-plugin.md` to add a new plugin under `plugins/<plugin-name>`.

## Validate structure

Run:

```bash
node scripts/validate-template.mjs
```
