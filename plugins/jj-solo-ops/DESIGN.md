# jj-solo-ops design notes

> **Agents:** deep-dive reference only. For task routing and what not to load, see [`../../AGENTS.md`](../../AGENTS.md).

## Research-backed design decisions

1. Bundle as a Cursor plugin, not only standalone skill files.
   - Rationale: plugins are the official unit for packaging skills + hooks + MCP in one distributable bundle.
2. Split one large jj guide into feature-focused skills.
   - Rationale: smaller skills improve trigger precision and reduce context load.
3. Add a router skill.
   - Rationale: dispatch by intent (setup / daily / publish / recover) is more predictable than one monolithic skill.
4. Use the hook only for deterministic guardrails.
   - Rationale: Cursor hooks are event-driven and suitable for allow/deny gates
     (see decision 5 below on why "ask" isn't part of that set in practice);
     business logic should stay in skills.
5. No "ask" tier - only `deny` or `allow`+notice.
   - Rationale: as of 2026-07, Cursor's `beforeShellExecution` `permission: "ask"`
     is a confirmed, unfixed platform bug (Cursor staff acknowledged it across
     several forum threads: "beforeShellExecution returns permission: ask but
     sandboxed Agent shell still runs the command", "Hook ASK output not
     stopping agent", "Hook return value ask has no practical effect", "The
     cursor hooks did not execute as expected" - first reports March 2026, no
     ETA as of this writing). In every reproduction, `ask` behaved identically
     to `allow`: the command executed and only the JSON was logged, never
     surfaced as a confirmation prompt. Only `deny` (or exit code 2) reliably
     blocks. The original design had force-push, `branch -D`,
     `filter-branch`/`filter-repo`, `push --mirror`, and `reflog expire
     --expire=now` all returning `"ask"` - meaning none of them were actually
     gated; they ran while merely printing a message nobody would see block
     anything. This was corrected by classifying each command as either a
     hard `deny` (irreversible or near-zero legitimate solo use: `push
     --mirror`, `filter-branch`/`filter-repo`, `reflog expire --expire=now`,
     and force-push that targets or might target trunk) or `allow` with an
     informational `notice` (force-push to an explicitly-named non-trunk
     branch; `branch -D`, which `jj op log`/`jj undo` generally recovers in
     colocated repos anyway). **Revisit condition**: if Cursor ships a fix
     making `ask` actually block pending user confirmation, re-promote the
     `notice`-tier cases (force-push to a named personal branch, `branch -D`)
     to real `ask` - they're marked as "would prefer ask" in
     `block-dangerous-git.py`.
   - Sources: forum.cursor.com threads "beforeShellExecution returns
     permission: ask but sandboxed Agent shell still runs the command"
     (155438), "Hook ASK output not stopping agent" (149002), "Hook return
     value \"ask\" has no practical effect" (152626), "The cursor hooks did
     not execute as expected" (155711).
6. `failClosed: false` by default.
   - Rationale considered and rejected: `failClosed: true` would make a crashed
     or missing-dependency hook block **every** matched shell command with no
     recourse until the user finds and disables the hook config. For a personal
     productivity guard (not a compliance control), a silently-inactive guard
     is a far better failure mode than a bricked shell. Every code path in
     `block-dangerous-git.py` and `run-guard.sh` is written to degrade to
     `{"permission":"allow"}` rather than crash, so `failClosed` is a backstop,
     not the primary safety mechanism.

## Path resolution (the trickiest correctness issue)

Cursor's documentation confirms working-directory conventions for
**project-level** `.cursor/hooks.json` (project root) and **user-level**
`~/.cursor/hooks.json` (`~/.cursor/`), but does not document, at the time this
was written, the working directory used for hooks bundled **inside a plugin**
manifest (`hooks: "hooks/hooks.json"`). Two conventions are both plausible:
relative to the plugin's own directory, or relative to the workspace root
(since this plugin is installed from a path inside the same repo it protects).

Rather than guess and risk a silently-broken guard, `hooks.json`'s command
tries both candidate paths explicitly, using `[ -f ... ]` existence checks
(not command exit status - see "A bug we found and fixed" below) to decide
which one to invoke, and falls back to a hardcoded `allow` JSON if neither
resolves. This was verified empirically (see "Verification performed") from
both directories.

Once a path is found, `hooks/run-guard.sh` re-derives its own absolute
directory via `dirname "$0"` and locates `block-dangerous-git.py` relative to
*itself*, not the caller's CWD. This removes a second layer of path ambiguity
and means only the outer `hooks.json` -> `run-guard.sh` hop needs the
dual-path fallback.

Every invocation names its interpreter explicitly (`sh run-guard.sh`,
`python3 block-dangerous-git.py`) rather than executing the file directly and
relying on its shebang + executable bit. This makes the guard resilient to
lost `+x` permissions, which commonly happens when plugins are distributed as
zip/tarball archives or checked out on filesystems that don't preserve Unix
permission bits.

## A bug we found and fixed: exit-code-2 vs `||` fallback chains

`block-dangerous-git.py` intentionally exits with code `2` on `deny`, matching
Cursor's documented convention ("Exit code 2 blocks the action, same as
returning deny") as a defense-in-depth signal alongside the JSON body.

The first version of `hooks.json` used a plain `||` fallback chain:

```
sh path/A || sh path/B || printf '...allow...'
```

This is wrong: `||` treats **any non-zero exit** as "try the next command",
and a correct `deny` result *is* a non-zero exit (2) by design. Empirically,
this caused the chain to run `path/A` (which correctly printed `deny` and
exited 2), then - because 2 is non-zero - fall through and *also* run the
final `printf` fallback, concatenating a second `{"permission":"allow"}` onto
stdout. Depending on how the caller parses stdout, this could silently
downgrade a `deny` to `allow`, which is the worst possible failure mode for a
safety guard.

Fixed by switching the outer chain to file-existence checks (`[ -f path ]`)
instead of command-success chaining, so the choice of *which* path to invoke
is independent of *what that path's own exit code turns out to be*. Verified
empirically that a `deny` now produces exactly one JSON object with exit code
2, from every tested CWD.

## Verification performed (not just reasoning)

All of the following were executed for real via a shell, not just reasoned
about:

- `scripts/test_block_dangerous_git.py`: 33 cases covering allow/deny/notice
  across quoting, chaining, env-var prefixes, `sudo`, absolute paths,
  combined short flags, force-push trunk/personal/ambiguous branch targeting
  (including refspec and combined-flag forms), and malformed/non-object JSON
  input. All pass.
- The JS-regex matcher (`\bgit\b|\brm\b|\.git|\.jj`) was tested in a real
  Node.js engine to confirm it does not false-positive on substrings like
  "digit", "legitimate", or "warm".
- The full `hooks.json` command string was extracted via `json.load` (to
  catch any JSON-escaping mistakes) and executed via `sh -c` from three
  different working directories: workspace root, plugin root, and an
  unrelated directory where neither candidate path exists. All three produced
  exactly one correctly-shaped JSON object.
- `run-guard.sh` was tested with `python3`/`python` both absent from `PATH`
  (via a minimal synthetic `PATH`) to confirm it degrades to an `allow`
  message instead of hanging or erroring.

## Deliberately deferred

- A `sessionStart` hook that proactively nudges the user to run
  `/jj-bootstrap` when `jj` is missing was considered and **not** implemented.
  The exact accepted output schema for `sessionStart` hooks was not
  independently verified against a live Cursor instance in this environment;
  shipping an unverified hook contract was judged worse than the current,
  fully-tested reactive behavior (the guard's deny message already adapts
  when `jj` is absent, and `jj-bootstrap`'s first step checks `jj version`).
- Full shell-grammar correctness (subshells, backticks, process substitution,
  here-docs) is out of scope. The tokenizer (`shlex` with `punctuation_chars`)
  handles quoting and the common operators (`&&`, `||`, `;`, `|`) correctly,
  which covers realistic agent-generated command chains.

## Official docs used

- Plugins: https://cursor.com/docs/plugins
- Plugin reference: https://cursor.com/docs/reference/plugins
- Hooks: https://cursor.com/docs/hooks
- MCP: https://cursor.com/docs/mcp
- Jujutsu docs: https://docs.jj-vcs.dev/latest/

## History

- This plugin superseded an earlier standalone skill,
  `.agents/skills/jj-solo-safe-fast/SKILL.md` (a single monolithic file
  covering setup/daily/publish/guardrails/config in one skill). That skill
  auto-invoked from `.agents/skills/` with no `disable-model-invocation`,
  which meant it kept firing even after this plugin existed, so the two
  competed and duplicated guidance. The old skill's still-useful content
  (config templates, trunk-mismatch substitution guidance, `jj absorb`
  quirk) was folded into `jj-bootstrap`/`jj-recover` here, and the old skill
  file was deleted so there is exactly one place to look for jj guidance in
  this repo.
- A later review (2026-07) found that half of this plugin's guard tiers were
  silently non-functional due to the Cursor `ask`-permission bug - see
  decision 5 above. The guard was redesigned around a `deny`/`notice` split
  instead of `deny`/`ask`/`allow`.

## Implementation mapping

- Router: `skills/jj-router/SKILL.md`
- Setup skill: `skills/jj-bootstrap/SKILL.md`
- Daily skill: `skills/jj-daily-stack/SKILL.md`
- Publish skill: `skills/jj-publish/SKILL.md`
- Recovery skill: `skills/jj-recover/SKILL.md`
- Hook config: `hooks/hooks.json`
- Hook launcher: `hooks/run-guard.sh`
- Hook logic: `scripts/block-dangerous-git.py`
- Hook regression tests: `scripts/test_block_dangerous_git.py`
