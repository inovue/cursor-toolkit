---
name: jj-router
description: Route solo version-control requests to the right jj skill. Use when the user asks about jj setup, daily commit shaping, push/review workflow, or recovery after mistakes.
---

Route to exactly one skill:

- Setup/migration/config questions -> `/jj-bootstrap`
- Daily coding and commit shaping -> `/jj-daily-stack`
- Push, bookmark, PR/review update flow -> `/jj-publish`
- Undo/recovery/confusion after history edits -> `/jj-recover`

If the request is ambiguous, ask one short clarifying question, then route.

The 4 target skills are invocation-disabled on their own (`disable-model-invocation: true`) so they only ever get reached through this router — don't let them compete for the same trigger phrases.

