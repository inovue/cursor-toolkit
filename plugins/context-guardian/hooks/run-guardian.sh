#!/bin/sh
# Locate our own directory regardless of the caller's CWD, so the hook works
# whether Cursor executes plugin hooks relative to the plugin root or to the
# workspace root (see DESIGN.md "Path resolution", reusing the pattern
# verified in the jj-solo-ops plugin).
SCRIPT_DIR="$(CDPATH= cd -- "$(dirname -- "$0")" >/dev/null 2>&1 && pwd)"
TARGET="$SCRIPT_DIR/../scripts/scan_context_health.py"
EVENT="$1"

if [ ! -f "$TARGET" ]; then
  printf '%s' '{}'
  exit 0
fi

if command -v python3 >/dev/null 2>&1; then
  exec python3 "$TARGET" "$EVENT"
elif command -v python >/dev/null 2>&1; then
  exec python "$TARGET" "$EVENT"
else
  printf '%s' '{}'
  exit 0
fi
