---
name: jj-bootstrap
description: Bootstrap jj for solo development safely. Use when setting up jj, migrating from Git, choosing colocate mode, or defining trunk/remote and safety config.
disable-model-invocation: true
---

Set up `jj` with guardrails before daily development. Reached via `/jj-router`, not auto-triggered directly.

## Profile (default: Balanced — don't ask up front)

Assume **Balanced** unless the user has explicitly said otherwise: rewrite freely on personal branches/bookmarks, never rewrite or force-push `trunk()`. The `jj-solo-ops` hook enforces the trunk half of this automatically, regardless of profile.

Only raise the profile question if the user asks for something stricter or looser:
- **Conservative**: prefer follow-up commits over rewriting even on personal branches.
- **Rewrite-heavy**: squash/absorb aggressively before every push, even mid-stack.

Don't gate any other step on this decision — it's an assumption to state once, not a checklist item to confirm.

## Steps

1. Verify `jj` is available:
   - run `jj version`
   - if command is missing, stop and install first: https://docs.jj-vcs.dev/latest/install-and-setup/
2. Confirm defaults (`origin` / `main`) and detect deviations with:
   - `jj git remote list`
   - `jj log -r "remote_bookmarks()"`
3. Initialize repo mode:
   - Existing Git: `jj git init --colocate`
   - Fresh clone: `jj git clone <url>`
4. Configure identity and safety (`jj config edit --user`):

   ```toml
   [user]
   name = "YOUR NAME"
   email = "YOUR_EMAIL@example.com"

   [git]
   private-commits = "description(glob:'private:*')"
   ```

5. Configure workspace aliases (`jj config edit --workspace`; adjust remote/trunk names to match step 2):

   ```toml
   [revset-aliases]
   "trunk()" = "main@origin"
   "immutable_heads()" = "builtin_immutable_heads() | trunk()"
   ```

   If trunk isn't `main@origin`, substitute directly, e.g. `"trunk()" = "master@origin"` or `"trunk()" = "main@upstream"`. If you change the trunk branch name here, also update `TRUNK_BRANCH_NAMES` in `scripts/block-dangerous-git.py` so the shell guard protects the right branch.
6. Verify rollback path:
   - run `jj op log`, `jj undo`, `jj op restore <op>`

Completion criteria:
- `jj st` works
- `trunk()` and `immutable_heads()` resolve correctly (`jj log -r "trunk()"`)
- rollback commands are confirmed usable
