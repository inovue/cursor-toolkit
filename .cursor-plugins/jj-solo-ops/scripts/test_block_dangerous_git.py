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
    # (stdin_payload_or_None, expected_permission, description)
    ("", "allow", "empty stdin"),
    ("not json {", "allow", "invalid json"),
    ("5", "allow", "valid json but not an object"),
    (json.dumps({"foo": "bar"}), "allow", "missing command key"),
    (json.dumps({"command": "git status"}), "allow", "benign git status"),
    (json.dumps({"command": "git reset --hard"}), "deny", "reset --hard"),
    (json.dumps({"command": "git reset --hard HEAD~3"}), "deny", "reset --hard with target"),
    (json.dumps({"command": "cd foo && git reset --hard"}), "deny", "reset --hard after &&"),
    (
        json.dumps({"command": 'git commit -m "please dont run git reset --hard"'}),
        "allow",
        "quoted mention in commit message must not false-positive",
    ),
    (json.dumps({"command": "git checkout -- file.txt"}), "allow", "checkout -- path restore is benign"),
    (json.dumps({"command": "git checkout -f"}), "deny", "checkout --force"),
    (json.dumps({"command": "git checkout feature-branch"}), "allow", "ordinary branch switch"),
    (json.dumps({"command": "git clean -fd"}), "deny", "clean -fd"),
    (json.dumps({"command": "git clean -n"}), "allow", "clean dry-run"),
    # Force-push: ambiguous / trunk-named targets are denied (safe default);
    # an explicit non-trunk branch is allowed with a notice, not "ask" (see
    # block-dangerous-git.py module docstring for why "ask" isn't used).
    (json.dumps({"command": "git push --force"}), "deny", "push --force, no branch named (ambiguous -> trunk)"),
    (json.dumps({"command": "git push -f"}), "deny", "push -f short flag, no branch named"),
    (json.dumps({"command": "git push --force origin"}), "deny", "push --force, remote only, no branch named"),
    (json.dumps({"command": "git push -uf origin main"}), "deny", "push combined short flag -uf targeting main"),
    (json.dumps({"command": "git push --force origin main"}), "deny", "push --force explicitly targeting main"),
    (json.dumps({"command": "git push --force origin master"}), "deny", "push --force explicitly targeting master"),
    (
        json.dumps({"command": "git push --force-with-lease origin HEAD:main"}),
        "deny",
        "push --force-with-lease refspec destination is main",
    ),
    (json.dumps({"command": "git push --force origin feature-x"}), "allow", "push --force to explicit non-trunk branch"),
    (
        json.dumps({"command": "git push --force-if-includes origin my-feature"}),
        "allow",
        "push --force-if-includes to explicit non-trunk branch",
    ),
    (json.dumps({"command": "git push"}), "allow", "ordinary push"),
    (json.dumps({"command": "rm -rf .git"}), "deny", "rm -rf .git"),
    (json.dumps({"command": "rm -rf node_modules"}), "allow", "unrelated rm -rf"),
    (json.dumps({"command": "sudo git reset --hard"}), "deny", "sudo wrapper"),
    (json.dumps({"command": "FOO=bar git reset --hard"}), "deny", "env-assignment prefix"),
    (json.dumps({"command": "/usr/bin/git reset --hard"}), "deny", "absolute path git"),
    (json.dumps({"command": "git branch -D old-feature"}), "allow", "branch -D (recoverable via jj op log -> notice, not blocked)"),
    (json.dumps({"command": "git push --mirror"}), "deny", "push --mirror (always denied, no legitimate solo use)"),
    (json.dumps({"command": "git filter-branch --force"}), "deny", "filter-branch (always denied)"),
    (
        json.dumps({"command": "git reflog expire --expire=now --all"}),
        "deny",
        "reflog expire now (always denied)",
    ),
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
        print("[%s] %-45s expected=%-6s actual=%-6s exit=%s" % (status, desc, expected, actual, code))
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
