#!/usr/bin/env python3
"""Guard against catastrophic Git commands for jj-solo-ops.

Reads a beforeShellExecution hook payload from stdin and prints a JSON
decision on stdout. Design priorities, in order:

1. Never crash without emitting valid JSON (fail open on any internal error;
   a locked-up shell is worse than a missed detection).
2. Avoid false positives on quoted strings (e.g. a commit message that only
   mentions a dangerous command as text).
3. Reduce false negatives from common obfuscations: env-var prefixes, sudo/
   command/exec wrappers, absolute paths, combined short flags (-uf), and
   command chaining (&&, ||, ;, |).
"""
import json
import os
import re
import shlex
import shutil
import sys

WRAPPER_WORDS = {"sudo", "command", "exec", "nice", "ionice", "env", "stdbuf", "time"}
ASSIGNMENT_RE = re.compile(r"^[A-Za-z_][A-Za-z0-9_]*=")
GLOBAL_GIT_FLAGS_WITH_VALUE = {"-C", "-c", "--git-dir", "--work-tree", "--namespace"}
BOUNDARY_TOKENS = {"&&", "||", ";", "|", "(", ")", "&"}
VCS_DIR_RE = re.compile(r"(^|/)\.(git|jj)(/.*)?$")
TRUNK_BRANCH_NAMES = {"main", "master"}


def emit(payload, exit_code=0):
    try:
        sys.stdout.write(json.dumps(payload, ensure_ascii=True) + "\n")
        sys.stdout.flush()
    except Exception:
        pass
    sys.exit(exit_code)


def tokenize(command):
    try:
        lexer = shlex.shlex(command, posix=True, punctuation_chars="&;|()<>")
        lexer.whitespace_split = True
        return list(lexer)
    except ValueError:
        return command.split()


def split_segments(tokens):
    segments = []
    current = []
    for tok in tokens:
        if tok in BOUNDARY_TOKENS:
            if current:
                segments.append(current)
                current = []
        else:
            current.append(tok)
    if current:
        segments.append(current)
    return segments


def basename_no_ext(token):
    name = os.path.basename(token)
    if name.lower().endswith(".exe"):
        name = name[:-4]
    return name


def skip_wrappers(tokens):
    idx = 0
    guard = 0
    while idx < len(tokens) and guard < 10:
        guard += 1
        tok = tokens[idx]
        if ASSIGNMENT_RE.match(tok):
            idx += 1
            continue
        if basename_no_ext(tok) in WRAPPER_WORDS:
            idx += 1
            continue
        break
    return tokens[idx:]


def find_git_subcommand(tokens):
    args = tokens[1:]
    i = 0
    while i < len(args):
        tok = args[i]
        if tok == "--":
            return None, []
        if tok.startswith("-"):
            if tok in GLOBAL_GIT_FLAGS_WITH_VALUE:
                i += 2
                continue
            i += 1
            continue
        return tok, args[i + 1 :]
    return None, []


def flag_present(args, long_names, short_char):
    for tok in args:
        if tok in long_names:
            return True
        if any(tok.startswith(name + "=") for name in long_names):
            return True
        if short_char and not tok.startswith("--") and re.match(r"^-[A-Za-z]+$", tok):
            if short_char in tok[1:]:
                return True
    return False


def extract_ref_branch_name(token):
    tok = token[1:] if token.startswith("+") else token
    if ":" in tok:
        _, _, dst = tok.rpartition(":")
        tok = dst
    if tok.startswith("refs/heads/"):
        tok = tok[len("refs/heads/") :]
    return tok or None


def classify_push_force_target(args):
    positionals = [a for a in args if not a.startswith("-")]
    if len(positionals) < 2:
        return "trunk"

    _remote, *refspecs = positionals
    branch_names = [extract_ref_branch_name(r) for r in refspecs]
    branch_names = [b for b in branch_names if b]
    if not branch_names:
        return "trunk"
    if any(b in TRUNK_BRANCH_NAMES for b in branch_names):
        return "trunk"
    return "personal"


def check_rm(cleaned):
    rest = cleaned[1:]
    has_recursive = any(re.match(r"^-[A-Za-z]*[rR][A-Za-z]*$", t) for t in rest)
    has_force = any(re.match(r"^-[A-Za-z]*f[A-Za-z]*$", t) for t in rest)
    targets_vcs_dir = any(
        VCS_DIR_RE.search(t) for t in rest if not t.startswith("-")
    )
    if has_recursive and has_force and targets_vcs_dir:
        return "deny", "rm -rf targeting .git/.jj deletes the version-control database itself."
    return None, None


def check_git(cleaned):
    subcommand, args = find_git_subcommand(cleaned)
    if subcommand is None:
        return None, None

    if subcommand == "reset" and "--hard" in args:
        return "deny", "git reset --hard discards uncommitted work irreversibly."

    if subcommand == "checkout" and flag_present(args, {"--force"}, "f"):
        return "deny", "git checkout --force discards local changes across the working tree."

    if subcommand == "clean" and flag_present(args, {"--force"}, "f"):
        return "deny", "git clean -f permanently deletes untracked files."

    if subcommand == "push" and "--mirror" in args:
        return "deny", "git push --mirror can overwrite or delete every ref on the remote, including trunk."

    if subcommand == "push" and flag_present(
        args, {"--force", "--force-with-lease", "--force-if-includes"}, "f"
    ):
        target = classify_push_force_target(args)
        if target == "trunk":
            return (
                "deny",
                "Force push targets trunk/main, or no branch was named so it might. "
                "Force-pushing trunk is never allowed, even solo.",
            )
        return "notice", "Force push to an explicitly-named non-trunk branch. Verify that's really what you meant."

    if subcommand == "branch" and flag_present(args, set(), "D"):
        return "notice", "git branch -D discards a local branch forcibly. `jj op log`/`jj undo` can usually recover it if colocated - verify before assuming so."

    if subcommand in ("filter-branch", "filter-repo"):
        return "deny", "History-rewriting command detected; not a normal part of solo daily work. Run it manually outside the agent shell if truly needed."

    if subcommand == "reflog" and "expire" in args and any(
        a.startswith("--expire=now") for a in args
    ):
        return "deny", "Expiring the reflog removes your Git-level recovery safety net for near-zero benefit."

    return None, None


def check_segment(tokens):
    if not tokens:
        return None, None

    cleaned = skip_wrappers(tokens)
    if not cleaned:
        return None, None

    head = basename_no_ext(cleaned[0])

    if head == "rm":
        return check_rm(cleaned)

    if head == "git":
        return check_git(cleaned)

    return None, None


def analyze(command):
    tokens = tokenize(command)
    segments = split_segments(tokens)
    best = (None, None)
    for seg in segments:
        try:
            verdict, reason = check_segment(seg)
        except Exception:
            verdict, reason = None, None
        if verdict == "deny":
            return "deny", reason
        if verdict == "notice" and best[0] is None:
            best = ("notice", reason)
    return best


def main():
    raw = sys.stdin.read()
    if not raw or not raw.strip():
        emit({"permission": "allow"})
        return

    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, ValueError):
        emit({"permission": "allow"})
        return

    if not isinstance(data, dict):
        emit({"permission": "allow"})
        return

    command = data.get("command")
    if not isinstance(command, str) or not command.strip():
        emit({"permission": "allow"})
        return

    try:
        verdict, reason = analyze(command)
    except Exception as exc:
        sys.stderr.write("jj-solo-ops guard error (failing open): %r\n" % (exc,))
        emit({"permission": "allow"})
        return

    jj_installed = shutil.which("jj") is not None

    if verdict == "deny":
        hint = (
            "jj is not installed; use `git reflog` for manual recovery, then run /jj-bootstrap."
            if not jj_installed
            else "Prefer `jj undo` or `jj op restore` for recovery instead of this command."
        )
        emit(
            {
                "permission": "deny",
                "user_message": "Blocked: %s %s" % (reason, hint),
                "agent_message": "jj-solo-ops guard blocked a destructive command: %s" % (reason,),
            },
            exit_code=2,
        )
        return

    if verdict == "notice":
        emit(
            {
                "permission": "allow",
                "user_message": "jj-solo-ops notice (not blocked): %s" % (reason,),
                "agent_message": "jj-solo-ops guard note (allowed, not blocked): %s" % (reason,),
            }
        )
        return

    emit({"permission": "allow"})


if __name__ == "__main__":
    main()
