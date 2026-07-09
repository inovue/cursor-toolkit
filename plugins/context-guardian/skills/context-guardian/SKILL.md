---
name: context-guardian
description: >-
  Reconcile AGENTS.md, .cursor/rules, and skills with the project's actual
  structure so future agent sessions don't waste tokens on stale, missing, or
  contradictory context. Use when the user asks to organize, clean up, or
  optimize the repo for AI agents; when you just made structural changes
  (new top-level dir, new package/plugin, moved or deleted files) that
  AGENTS.md doesn't mention yet; or when invoked by the context-guardian
  hook's findings (sessionStart additional_context or a stop followup_message
  naming this skill).
---

# context-guardian

Fix documentation drift, don't redesign the repo. Keep diffs minimal and only touch what's actually stale.

## 1. Get findings

Run the detector directly (fast, deterministic, no guessing):

```bash
python3 plugins/context-guardian/scripts/scan_context_health.py report
```

If this plugin is installed elsewhere without the `plugins/` path, fall back to searching for `scan_context_health.py` under the installed plugin directory.

## 2. Fix each finding

| Finding id | Fix |
|---|---|
| `missing_agents_md` | Create `AGENTS.md` at repo root: purpose, directory map, task-routing table, invariants, common mistakes. Base it on an actual scan of the repo (manifests, entry points, top-level dirs) - don't invent structure. |
| `undocumented_top_level` | Add the new entries to AGENTS.md's directory map / routing table, or if intentionally out of scope for agents (e.g. a generated/vendor dir), note that explicitly so it isn't mistaken for an oversight. |
| `broken_doc_link` | Fix the path, or remove the dangling reference if the thing it pointed to is gone. |
| `bloated_always_rule` / `always_rules_total_bloated` | Trim the rule to its essentials (target <50 lines); move detail into a scoped rule (`globs:` instead of `alwaysApply: true`) or into AGENTS.md and link to it instead of duplicating. |
| `skill_missing_frontmatter` | Add `name` and `description` to the skill's frontmatter per Cursor skill conventions. |
| `oversized_skill` | Split with progressive disclosure: keep the core steps in `SKILL.md`, move reference material to a linked file. |

Only edit what's flagged or directly implied by a flagged item. Don't do a general rewrite.

## 3. Snapshot when done

After fixes are applied (or you've deliberately decided an item doesn't need a doc change), record the new baseline so the same drift isn't re-flagged next session:

```bash
python3 plugins/context-guardian/scripts/scan_context_health.py snapshot
```

## 4. Report back

Give a short summary (2-4 bullets) of what changed. If `report` produced no findings, say so briefly and don't take further action.

## Notes

- This skill is reconciliation, not a general refactor tool - never restructure unrelated code or docs.
- `style`-severity findings (rule/skill hygiene) are worth fixing opportunistically but aren't urgent; `high`-severity findings (missing AGENTS.md, undocumented structure, broken links) are why this skill usually got invoked.
- The hook that invokes this skill is defined in `../../hooks/hooks.json` / `../../scripts/scan_context_health.py` - see `../../DESIGN.md` for why it's tuned to stay quiet by default.
