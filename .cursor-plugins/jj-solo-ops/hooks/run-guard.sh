#!/bin/sh
# Locate our own directory regardless of the caller's CWD, so the guard works
# whether Cursor executes plugin hooks relative to the plugin root or to the
# workspace root. See DESIGN.md "Path resolution" for why this is needed.
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" >/dev/null 2>&1 && pwd)"
TARGET="$SCRIPT_DIR/../scripts/block-dangerous-git.py"

if [ ! -f "$TARGET" ]; then
  printf '%s' '{"permission":"allow","agent_message":"jj-solo-ops guard script not found; failing open"}'
  exit 0
fi

if command -v python3 >/dev/null 2>&1; then
  exec python3 "$TARGET"
elif command -v python >/dev/null 2>&1; then
  exec python "$TARGET"
else
  printf '%s' '{"permission":"allow","agent_message":"no python runtime found; jj-solo-ops guard skipped"}'
  exit 0
fi
