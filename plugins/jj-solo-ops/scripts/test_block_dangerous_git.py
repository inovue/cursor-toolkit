#!/usr/bin/env python3
"""Empirical regression test for block-dangerous-git.py.

Run directly: python3 scripts/test_block_dangerous_git.py
Exits non-zero if any case fails.
"""
import json
import os
import subprocess
import sys

SCRIPT = os.path.join(os.path.dirname(__file__), "block-dangerous-git.py")

CASES = [
    ("", "allow", "empty stdin"),
    ("not json {", "allow", "invalid json"),
    ("5", "allow", "valid json but not an object"),
    (json.dumps({"foo": "bar"}), "allow", "missing command key"),
    (json.dumps({"command": "git status"}), "allow", "benign git status"),
    (json.dumps({"command": "git reset --hard"}), "deny", "reset --hard"),
    (json.dumps({"command": "git checkout -f"}), "deny", "checkout --force"),
    (json.dumps({"command": "git clean -fd"}), "deny", "clean -fd"),
    (json.dumps({"command": "git push --force"}), "deny", "push --force ambiguous target"),
    (json.dumps({"command": "git push --force origin main"}), "deny", "push --force main"),
    (json.dumps({"command": "git push --force origin feature-x"}), "allow", "push --force non-trunk"),
    (json.dumps({"command": "rm -rf .git"}), "deny", "rm -rf .git"),
    (json.dumps({"command": "rm -rf node_modules"}), "allow", "unrelated rm -rf"),
    (json.dumps({"command": "sudo git reset --hard"}), "deny", "sudo wrapper"),
]


def run_case(payload):
    proc = subprocess.run(
        [sys.executable, SCRIPT],
        input=payload,
        capture_output=True,
        text=True,
        timeout=5,
    )
    try:
        out = json.loads(proc.stdout.strip() or "{}")
    except json.JSONDecodeError:
        out = {}
    return out, proc.returncode, proc.stderr


def main():
    failures = []
    for payload, expected, desc in CASES:
        out, code, stderr = run_case(payload)
        actual = out.get("permission")
        ok = actual == expected
        status = "PASS" if ok else "FAIL"
        print("[%s] %-35s expected=%-6s actual=%-6s exit=%s" % (status, desc, expected, actual, code))
        if not ok:
            failures.append((desc, expected, actual, stderr))

    if failures:
        print("\n%d/%d cases FAILED:" % (len(failures), len(CASES)))
        for desc, expected, actual, stderr in failures:
            print(" - %s: expected %s, got %s" % (desc, expected, actual))
            if stderr.strip():
                print("   stderr: %s" % stderr.strip())
        sys.exit(1)

    print("\nAll %d cases passed." % len(CASES))


if __name__ == "__main__":
    main()
