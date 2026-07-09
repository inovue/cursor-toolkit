# cursor-toolkit

Cursor Marketplace plugin monorepo for iterative plugin and skill development.

**Agents:** read [`AGENTS.md`](AGENTS.md) first — task routing, invariants, and what not to load.

## Repository layout

| Path | Purpose |
|------|---------|
| `.cursor-plugin/marketplace.json` | Marketplace metadata + plugin registry |
| `plugins/<name>/` | Self-contained plugin bundles (skills, hooks, scripts) |
| `docs/` | Operational docs (how to add plugins) |
| `scripts/` | Validation (`validate-template.mjs`) |
| `.cursor/rules/` | Scoped Cursor agent rules |

**Active plugins:**
- [`plugins/jj-solo-ops`](plugins/jj-solo-ops) — Jujutsu solo workflow + shell guard.
- [`plugins/context-guardian`](plugins/context-guardian) — automatically keeps `AGENTS.md`/rules/skills in sync with the repo.

## Add another plugin

See [`docs/add-a-plugin.md`](docs/add-a-plugin.md).

## Validate structure

```bash
node scripts/validate-template.mjs
```

## Verify plugin regression tests

```bash
python3 plugins/jj-solo-ops/scripts/test_block_dangerous_git.py
python3 plugins/context-guardian/scripts/test_scan_context_health.py
```
