---
name: jj-publish
description: Publish jj work safely to Git remotes. Use for bookmarks, fetch/rebase sync, push flow, and review update strategy.
disable-model-invocation: true
---

Publish with explicit target and minimal surprise. Reached via `/jj-router`, not auto-triggered directly.

## Steps

1. Create explicit bookmark:
   - `jj bookmark create <feature-name> -r @-`
   - `jj bookmark track <feature-name>`
2. Sync before push:
   - `jj git fetch`
   - `jj rebase -d trunk()`
3. Push:
   - `jj git push`
4. Update after feedback (see profile in `/jj-bootstrap`; default Balanced):
   - Conservative: add follow-up commits, avoid rewriting what's already pushed
   - Balanced / Rewrite-heavy: `jj squash` / `jj absorb` / `jj rebase` then push again
5. Never rewrite trunk:
   - no force-push to `main`/`trunk`, under any profile
   - the `jj-solo-ops` shell guard blocks trunk-targeted (or ambiguous) force-push at the Git level as a backstop, but don't rely on it — treat this as a hard personal rule

Completion criteria:
- push target is explicit
- update flow is consistent with the active profile

