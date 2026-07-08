# Add a plugin

This repository supports adding multiple plugins over time.

## 1) Create a plugin folder

Create a new folder under `plugins/<plugin-name>`:

```text
plugins/<plugin-name>/
  .cursor-plugin/plugin.json
  README.md
  skills/
  hooks/
  agents/
  commands/
  scripts/
```

At minimum, only create the directories your plugin actually uses.

## 2) Add plugin manifest

Add `.cursor-plugin/plugin.json` and ensure:

- `name` is lowercase kebab-case and unique
- `version`, `description`, `author` are present
- relative paths (for `skills`, `hooks`, etc.) are correct

## 3) Register plugin in marketplace.json

Append a new entry to `.cursor-plugin/marketplace.json`:

```json
{
  "name": "<plugin-name>",
  "path": "plugins/<plugin-name>"
}
```

## 4) Validate

Run:

```bash
node scripts/validate-template.mjs
```

Fix any reported missing folders/files before publishing.

## Notes

- Current canonical plugin path is `plugins/jj-solo-ops`.
- Keep all new and existing plugins in `plugins/` for consistency.
