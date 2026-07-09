# Agent guide — cursor-toolkit

**Read this file first.** This repository is a **Cursor Marketplace plugin monorepo**, not an application codebase. Most agent mistakes here come from treating it like a product repo or duplicating guidance that already lives inside plugins.

## What this repo is

| Layer | Purpose | Location |
|-------|---------|----------|
| Marketplace | Registers distributable plugins | `.cursor-plugin/marketplace.json` |
| Plugins | Self-contained Cursor plugin bundles | `plugins/<name>/` |
| Ops docs | How to add plugins, conventions | `docs/` |
| Validation | Structural checks after edits | `scripts/validate-template.mjs` |

**Active plugins:**
- `plugins/jj-solo-ops` — Jujutsu (`jj`) solo workflow skills + shell guard hook.
- `plugins/context-guardian` — automatically keeps `AGENTS.md`/`.cursor/rules`/skills in sync with the repo via `sessionStart`/`stop` hooks (this file is one of the things it watches).

## Task routing (load only what you need)

| If the user wants to… | Go here | Do **not** load |
|----------------------|---------|-----------------|
| Add or scaffold a new plugin | `docs/add-a-plugin.md` | Plugin skill bodies, `DESIGN.md` |
| Change jj workflow guidance | `plugins/jj-solo-ops/skills/` via `jj-router` | Invent parallel git-centric flows |
| Change shell guard behavior | `plugins/jj-solo-ops/scripts/block-dangerous-git.py` + tests | `DESIGN.md` unless architecture changes |
| Understand guard/hook design rationale | `plugins/jj-solo-ops/DESIGN.md` or `plugins/context-guardian/DESIGN.md` | All skill files |
| Fix stale/missing agent docs (AGENTS.md, rules, skills) | `plugins/context-guardian/skills/context-guardian/SKILL.md` | Manual ad-hoc audits - use the skill so the baseline snapshot stays accurate |
| Validate repo structure | Run `node scripts/validate-template.mjs` | — |
| Run guard/detector regression tests | `python3 plugins/jj-solo-ops/scripts/test_block_dangerous_git.py` and `python3 plugins/context-guardian/scripts/test_scan_context_health.py` | — |

### jj version-control requests

This repo's jj guidance lives **only** in the `jj-solo-ops` plugin:

1. Route through **`jj-router`** (`plugins/jj-solo-ops/skills/jj-router/SKILL.md`).
2. Leaf skills (`jj-bootstrap`, `jj-daily-stack`, `jj-publish`, `jj-recover`) have `disable-model-invocation: true` — never bypass the router or re-create their content elsewhere.
3. Do **not** add root-level `.agents/skills/` or duplicate jj docs under `docs/` (removed intentionally; see `DESIGN.md` History).

## Directory map

```text
cursor-toolkit/
├── AGENTS.md                 ← you are here
├── .cursor/rules/            ← always-on + scoped agent rules
├── .cursor-plugin/
│   └── marketplace.json      ← plugin registry (name + path)
├── docs/
│   └── add-a-plugin.md       ← plugin scaffolding procedure
├── plugins/
│   └── <plugin-name>/
│       ├── .cursor-plugin/plugin.json
│       ├── README.md
│       ├── skills/*/SKILL.md
│       ├── hooks/hooks.json  (optional)
│       └── scripts/          (optional)
└── scripts/
    └── validate-template.mjs
```

Only create subdirectories a plugin actually uses (`agents/`, `commands/`, etc. are optional — see `docs/add-a-plugin.md`).

## Invariants (never violate)

1. **Plugin code stays under `plugins/<name>/`.** Do not move skills, hooks, or scripts to the repo root.
2. **Register every plugin** in `.cursor-plugin/marketplace.json` with matching `name` and `path`.
3. **`plugin.json` `name` must equal** the marketplace entry `name` (kebab-case).
4. **After structural changes**, run `node scripts/validate-template.mjs` and fix all errors before finishing.
5. **Hook changes require tests.** Edit `block-dangerous-git.py` together with `test_block_dangerous_git.py`; run the test file.
6. **Gating hooks (`beforeShellExecution` etc.) use `deny` or `allow`+`notice` only** — Cursor's `permission: "ask"` is broken as of 2026-07; see `plugins/jj-solo-ops/DESIGN.md` decision 5.
7. **Hook path resolution:** any plugin's `hooks.json` uses file-existence checks (`[ -f ... ]`), never `||` chains on command exit codes (deny exits 2 and would fall through). See `plugins/jj-solo-ops/DESIGN.md`.
8. **Minimize scope.** This repo maintains plugins; do not add unrelated app code, CI boilerplate, or docs the user did not ask for.
9. **Don't hand-edit repo structure without letting `context-guardian` reconcile.** After adding/moving top-level dirs or plugins, either update `AGENTS.md` yourself or run the `context-guardian` skill so its baseline snapshot doesn't drift from reality.

## Version control in this workspace

The workspace itself is managed with **Jujutsu** (`.jj/` present). When working on repo files, normal file edits apply. For jj-specific user workflows, use the `jj-solo-ops` plugin skills — do not mix ad-hoc git advice with plugin guidance.

## Common agent mistakes

| Mistake | Correct action |
|---------|----------------|
| Creating `.agents/skills/` at repo root | Use `plugins/<name>/skills/` inside a plugin |
| Editing marketplace without `plugin.json` | Keep both in sync; validate |
| Loading all skill files for any jj question | Load `jj-router` only; it dispatches |
| Reading full `DESIGN.md` for a one-line skill tweak | Read the specific `SKILL.md` |
| Adding `permission: "ask"` to hooks | Use `deny` or `allow` with `notice` |
| Duplicating README content into AGENTS.md | Link to the canonical file |

## Checklist before completing plugin work

- [ ] `plugins/<name>/.cursor-plugin/plugin.json` exists and paths are correct
- [ ] Entry added/updated in `.cursor-plugin/marketplace.json`
- [ ] `plugins/<name>/README.md` describes install + verify steps
- [ ] `node scripts/validate-template.mjs` passes
- [ ] Hook/guard changes: regression tests pass

## Related files (by depth)

| Depth | File | When |
|-------|------|------|
| Quick | `README.md` | Human-oriented repo overview |
| Procedure | `docs/add-a-plugin.md` | Adding a plugin |
| Plugin | `plugins/<name>/README.md` | Install and verify one plugin |
| Deep | `plugins/jj-solo-ops/DESIGN.md` | Guard architecture, path resolution, history |
| Deep | `plugins/context-guardian/DESIGN.md` | Drift-detection design, debounce/loop-limit rationale |
