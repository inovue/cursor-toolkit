# Add a plugin

Canonical procedure for adding a plugin to this monorepo. Agent orientation: [`../AGENTS.md`](../AGENTS.md).

## 1) Create a plugin folder

```text
plugins/<plugin-name>/
  .cursor-plugin/plugin.json   # required
  README.md                    # required — install + verify steps
  skills/                      # optional
  hooks/                       # optional
  scripts/                     # optional
  agents/                      # optional
  commands/                    # optional
```

Only create directories your plugin actually uses.

## 2) Add plugin manifest

`plugins/<plugin-name>/.cursor-plugin/plugin.json`:

- `name` — lowercase kebab-case, unique across this repo
- `version`, `description`, `author` — required
- Relative paths (`skills`, `hooks`, etc.) must point to existing directories

### Skill routing (recommended for multi-skill plugins)

If a plugin has several related skills, use a **router** skill for intent dispatch and set `disable-model-invocation: true` on leaf skills so they do not compete for auto-trigger. See `plugins/jj-solo-ops/skills/jj-router/SKILL.md` as the reference pattern.

## 3) Register in marketplace.json

Append to `.cursor-plugin/marketplace.json`:

```json
{
  "name": "<plugin-name>",
  "path": "plugins/<plugin-name>"
}
```

`name` must exactly match `plugin.json` `name`.

## 4) Validate

```bash
node scripts/validate-template.mjs
```

Fix all reported errors before finishing.

## 5) Plugin README

Each plugin needs `plugins/<plugin-name>/README.md` with:

- What the plugin provides
- Local install steps (Cursor Customize → add plugin path)
- Verify commands (tests, smoke checks)

## Notes

- Keep all plugins under `plugins/` for consistency.
- Do not add root-level `.agents/skills/` — skills belong inside plugin bundles.
- Hook changes that affect guard logic require regression tests in `scripts/`.
