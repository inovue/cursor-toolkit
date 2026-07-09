# cursor-toolkit

Cursor Marketplace plugin monorepo for iterative plugin and skill development.

**Agents:** read [`AGENTS.md`](AGENTS.md) first — task routing, invariants, and what not to load.

## Repository layout

| Path | Purpose |
|------|---------|
| `.cursor-plugin/marketplace.json` | Marketplace metadata + plugin registry |
| `plugins/jj-solo-ops/` | Active plugin bundle (skills, hooks, scripts) |
| `docs/` | Operational docs (how to add plugins) |
| `scripts/` | Validation (`validate-template.mjs`) |
| `.cursor/rules/` | Scoped Cursor agent rules |

**Active plugin:**
- [`plugins/jj-solo-ops`](plugins/jj-solo-ops) — Jujutsu solo workflow + shell guard.

## Add another plugin

See [`docs/add-a-plugin.md`](docs/add-a-plugin.md).

## Validate structure

```bash
node scripts/validate-template.mjs
```

## Verify plugin regression tests

```bash
python3 plugins/jj-solo-ops/scripts/test_block_dangerous_git.py
```
