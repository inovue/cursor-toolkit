# context-guardian design notes

> **Agents:** deep-dive reference only. For task routing, see [`../../AGENTS.md`](../../AGENTS.md).

## Origin

This plugin generalizes a manual workflow performed once in this repo (auditing and rewriting `AGENTS.md`, `.cursor-plugin`, `docs/`, and `scripts/validate-template.mjs` to keep them accurate and non-redundant). The goal here is to make that upkeep continuous and automatic, for this repo and any other repo the plugin is installed into.

## Requirements driving the design

The user asked for a plugin that:

1. Is generic - not specific to this repo's plugin-monorepo shape.
2. Runs automatically "at good moments" during ongoing development, not only when explicitly invoked.
3. Keeps the project in an optimal state for agents on an ongoing basis.
4. Behaves "like air" - invisible and zero burden to the human developer.
5. May assume the latest Cursor features.

## Research-backed design decisions

1. **Two-tier architecture: deterministic detector + LLM skill.**
   - Rationale: "always watching" must be near-free. `scripts/scan_context_health.py` does only filesystem scans, regex, and hashing - no model call, no network, sub-second on typical repos. The expensive part (deciding *what* to write in `AGENTS.md`, whether a new directory deserves documentation) genuinely needs judgment, so it's delegated to the `context-guardian` skill, invoked only when the detector finds something.

2. **`sessionStart` for the ambient nudge, `stop` for the one-shot self-heal.**
   - `sessionStart`'s `additional_context` output is injected into the agent's system context, not shown as a chat message - this is the literal "invisible to the developer" channel. Confirmed via Cursor's hooks reference (`cursor.com/docs/hooks`): sessionStart is fire-and-forget and its response is not enforced/blocking.
   - `stop`'s `followup_message` is the only mechanism that can make the *same* agent autonomously keep working after finishing a turn (it's resubmitted as the next user turn). Reserved for high-confidence drift only (missing `AGENTS.md`, undocumented new top-level structure, broken doc links) - not used for style nits, so it doesn't turn every turn into two turns.
   - Considered and rejected: a Cursor **Automation** (scheduled cron agent) instead of hooks. Automations require separate setup in the Automations editor, run as a disconnected job rather than reacting to the developer's actual session, and are the opposite of "installs once, then invisible." Hooks piggyback on sessions that are already happening.

3. **First-run bootstrap is silent.**
   - On the very first scan of a repo (no state file yet), the current top-level structure is adopted as the baseline without generating any findings for pre-existing directories. Otherwise, installing this plugin into an existing large repo would immediately dump a wall of "undocumented" complaints - the opposite of "no burden."
   - `missing_agents_md` is the one exception: it is unconditional, because an agent with zero orientation doc is the exact failure mode this plugin exists to prevent.

4. **Defense-in-depth against nagging and infinite loops** (lesson carried over from `jj-solo-ops`'s exit-code bug postmortem - never trust a single mechanism):
   - `stop` relies on Cursor's own documented `loop_count` (0 on the first stop, incremented per auto-followup) *and* an explicit `loop_limit: 1` in `hooks.json`, so at most one autonomous self-heal fires per conversation even if one guard is misread.
   - `sessionStart` debounces identical findings for `debounce_hours` (default 24h) via a state file, so a repo with a known, not-yet-fixed issue doesn't repeat the same nudge every single new session.
   - A `snapshot` mode lets the skill (or a human) explicitly mark structure as reconciled, which prevents the detector from re-flagging entries the team decided not to document.

5. **Fail open everywhere, plus an explicit kill switch.**
   - Every hook mode is wrapped in a top-level try/except that degrades to `{}` (a true no-op for both `sessionStart` and `stop`) rather than crashing or blocking a session.
   - `.cursor/context-guardian.config.json` with `"enabled": false` gives the developer a one-line way to fully silence the plugin without uninstalling it - "no burden" includes the option to opt out trivially.

6. **Path resolution reuses the pattern verified in `jj-solo-ops`.**
   - Whether Cursor resolves a plugin-bundled `hooks.json`'s relative `command` against the plugin root or the workspace root is still not documented for plugin-bundled hooks (only project-level and user-level conventions are). Rather than re-derive this, `hooks.json` uses the same `[ -f ... ]` existence-check dual-path fallback already empirically verified in `jj-solo-ops/DESIGN.md`, and `run-guardian.sh` re-locates itself via `dirname "$0"` before finding `scan_context_health.py`.

7. **Generic detection, not monorepo-specific.**
   - Checks are limited to signals that make sense in any repo: presence of `AGENTS.md`/`CLAUDE.md`, whether new top-level entries are mentioned in it, `.cursor/rules/` bloat (per Cursor's own <50-line rule guidance), skill frontmatter/size hygiene (per Cursor's skill-authoring guidance, <500 lines), and dangling relative links inside `AGENTS.md`/`README.md`. Nothing assumes a `plugins/` or marketplace layout - that stays specific to `cursor-toolkit`'s own `AGENTS.md` and `scripts/validate-template.mjs`, not this plugin.

## Verification performed (not just reasoning)

A second dogfooding pass (2026-07) exercised the real hook contract end-to-end, not just the Python module in isolation:

- **Path resolution**: the exact `hooks.json` command strings (extracted via `json.load` to avoid shell-escaping mistakes, matching the `jj-solo-ops` verification method) were run via `sh -c` from three CWDs - workspace root, plugin root, and an unrelated directory. All three produced valid JSON with exit 0, and a forced finding (temporarily renamed `AGENTS.md`) confirmed the `if`/`elif` branches both genuinely execute the detector rather than coincidentally falling through to the `{}` default.
- **Degraded-environment behavior**: `run-guardian.sh` was run with a `PATH` containing no `python3`/`python` (only core shell utilities) and with `scan_context_health.py` deleted entirely. Both degrade to `{}` / exit 0, never hang or error.
- **Latency budget**: warm/cold runs on this repo and on a synthetic repo with ~4,500 files (including a 300-package nested `node_modules` tree placed *inside* a scanned `plugins/*/skills` path, specifically to stress the recursive ignore-pruning in `iter_files`) all completed in 35-50ms - about 1% of the 5s hook timeout. `top_level_entries` uses a single non-recursive `os.listdir`, so top-level scan cost is independent of how large ignored subtrees are.
- **Concurrency**: 20 threads and 30 parallel OS processes issued simultaneous `sessionStart`/`stop` calls against a shared fresh state directory. No invalid JSON output, no tracebacks, and the state file stayed parseable throughout - `save_json` now writes to a same-directory temp file and `os.replace()`s it, so even the last-writer-wins race can never leave a half-written/corrupted file (an earlier version wrote in place; this was tightened after the race test, even though no corruption was observed even without it).
- **Filesystem edge cases**: a corrupted `state.json`, a `chmod 000` rule file, a symlink loop inside a scanned skills directory, a binary/non-UTF-8 `SKILL.md`, an unset `CURSOR_PROJECT_DIR` (falls back to `cwd`), a repo pointed at a nonexistent directory, and a completely empty repo were all tried. None crashed; each degraded to either "no finding" or the one specifically-relevant finding (e.g. `missing_agents_md`).
- **Token-cost bound**: `render_findings()` caps injected `additional_context`/`followup_message` bodies to `MAX_FINDINGS_IN_MESSAGE` (5) bullets plus a `"...and N more"` line, verified with a 10-broken-link fixture - so a pathological repo can't balloon the per-session token cost of the passive check.
- **Self-healing without the skill**: manually editing `AGENTS.md` to mention a previously-flagged directory clears the finding on the very next scan, even without running `snapshot` - `check_stale_structure` re-reads `AGENTS.md` fresh every call rather than trusting a cached "is this documented" bit.

## Known limitation (not independently verified against a live Cursor session)

Cursor's docs describe `loop_count` as "how many times the stop hook has already triggered an automatic follow-up **for this conversation**" (cumulative, not per-turn). If that holds, once one auto-followup fires in a long-running conversation, `loop_count > 0` for the rest of that same conversation, so a *second*, unrelated piece of high-severity drift introduced later in the same conversation won't get an autonomous stop-triggered fix - it will surface on the *next new* conversation's `sessionStart` nudge instead. This is an intentional defense-in-depth trade-off (see decision 4), not a bug, but it means "at most one self-heal per conversation" rather than "one per drift event." Revisit if Cursor's hooks docs clarify `loop_count` resets per-drift rather than per-conversation.

## Deliberately deferred

- Tracking edits via `afterFileEdit` to compute a precise "what changed this turn" diff was considered and dropped in favor of a full-but-shallow structure rescan at `stop` - simpler, still cheap, and avoids a second piece of session-scoped state to maintain.
- Auto-writing `AGENTS.md` content directly from the detector script (no LLM) was considered and rejected: deciding what's worth documenting requires judgment about the project, which the deterministic script deliberately does not attempt.

## Official docs used

- Hooks: https://cursor.com/docs/hooks
- Plugins: https://cursor.com/docs/plugins
- Skills authoring guidance: Cursor's built-in `create-skill` skill (line-count and frontmatter conventions referenced above)

## Implementation mapping

- Skill: `skills/context-guardian/SKILL.md`
- Hook config: `hooks/hooks.json`
- Hook launcher: `hooks/run-guardian.sh`
- Detector/state/report/snapshot CLI: `scripts/scan_context_health.py`
- Regression tests: `scripts/test_scan_context_health.py`
