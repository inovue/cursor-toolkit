#!/usr/bin/env python3
"""Deterministic, no-LLM detector for agent-context drift.

Modes (argv[1]):
  sessionStart  - read Cursor's sessionStart hook payload on stdin, emit
                  {"additional_context": "..."} or {} on stdout.
  stop          - read Cursor's stop hook payload on stdin, emit
                  {"followup_message": "..."} or {} on stdout.
  report        - human/agent-readable findings on stdout (no hook JSON
                  envelope). Used by the context-guardian skill.
  snapshot      - record the current repo structure + AGENTS.md hash as the
                  reconciled baseline. Used by the context-guardian skill
                  after it finishes fixing findings.

Design priorities, in order:
1. Never crash without emitting a safe, valid default for the active mode
   (fail open - a broken detector must not block or spam a session).
2. Never re-flag something the skill already reconciled or a human already
   accepted (state file + snapshot mode).
3. Stay cheap: no network, shallow filesystem scans, no LLM calls here.
"""
import hashlib
import json
import os
import re
import sys
import tempfile
import time

DEFAULT_IGNORE_TOP_LEVEL = {
    ".git", ".jj", ".hg", ".svn", ".cursor", ".vscode", ".idea",
    "node_modules", "venv", ".venv", "__pycache__", "dist", "build",
    ".next", ".cache", ".DS_Store", ".pytest_cache", ".mypy_cache",
    ".terraform", "coverage",
}
AGENTS_MD_NAMES = ["AGENTS.md", "CLAUDE.md", "AGENT.md"]
ALWAYS_RULE_LINE_WARN = 80
TOTAL_ALWAYS_RULE_WARN = 150
SKILL_MAX_LINES = 500
DEFAULT_DEBOUNCE_HOURS = 24
MAX_FINDINGS_IN_MESSAGE = 5  # cap injected-context/followup size regardless of how many findings exist


def project_dir():
    return os.environ.get("CURSOR_PROJECT_DIR") or os.getcwd()


def state_paths(root):
    state_dir = os.path.join(root, ".cursor", "context-guardian")
    return state_dir, os.path.join(state_dir, "state.json")


def load_json(path, default):
    try:
        with open(path, "r", encoding="utf-8") as fh:
            return json.load(fh)
    except Exception:
        return default


def save_json(path, data):
    # Write-to-temp-then-rename so concurrent sessions (parallel agents/hooks)
    # can never observe or leave behind a partially-written/corrupted state
    # file; os.replace is atomic on the same filesystem on POSIX and Windows.
    # Last-writer-wins on the rename itself is an accepted trade-off - this is
    # a convenience cache, not a source of truth worth locking for.
    try:
        directory = os.path.dirname(path)
        os.makedirs(directory, exist_ok=True)
        fd, tmp_path = tempfile.mkstemp(dir=directory, prefix=".state-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as fh:
                json.dump(data, fh, indent=2, sort_keys=True)
            os.replace(tmp_path, path)
        finally:
            if os.path.exists(tmp_path):
                try:
                    os.remove(tmp_path)
                except Exception:
                    pass
    except Exception:
        pass


def load_config(root):
    cfg = load_json(os.path.join(root, ".cursor", "context-guardian.config.json"), {})
    if not isinstance(cfg, dict):
        cfg = {}
    return {
        "enabled": cfg.get("enabled", True),
        "debounce_hours": cfg.get("debounce_hours", DEFAULT_DEBOUNCE_HOURS),
    }


def read_stdin_json():
    try:
        raw = sys.stdin.read()
    except Exception:
        return {}
    try:
        data = json.loads(raw) if raw.strip() else {}
    except Exception:
        return {}
    return data if isinstance(data, dict) else {}


def find_agents_md(root):
    for name in AGENTS_MD_NAMES:
        path = os.path.join(root, name)
        if os.path.isfile(path):
            return path
    return None


def read_text(path):
    try:
        with open(path, "r", encoding="utf-8", errors="replace") as fh:
            return fh.read()
    except Exception:
        return ""


def top_level_entries(root):
    try:
        entries = os.listdir(root)
    except Exception:
        return set()
    result = set()
    for name in entries:
        if name in DEFAULT_IGNORE_TOP_LEVEL or name.startswith("."):
            continue
        result.add(name)
    return result


def iter_files(root, patterns_dirs, filename):
    """Yield files named `filename` under any of the given relative dirs, depth-limited."""
    for rel_dir in patterns_dirs:
        base = os.path.join(root, rel_dir)
        if not os.path.isdir(base):
            continue
        for dirpath, dirnames, filenames in os.walk(base):
            dirnames[:] = [d for d in dirnames if d not in DEFAULT_IGNORE_TOP_LEVEL]
            if filename in filenames:
                yield os.path.join(dirpath, filename)


def parse_frontmatter(text):
    match = re.match(r"^---\r?\n([\s\S]*?)\r?\n---", text)
    if not match:
        return None
    fm = {}
    for line in match.group(1).split("\n"):
        idx = line.find(":")
        if idx == -1:
            continue
        fm[line[:idx].strip()] = line[idx + 1:].strip()
    return fm


def check_missing_agents_md(root, findings):
    if find_agents_md(root) is None:
        findings.append({
            "id": "missing_agents_md",
            "severity": "high",
            "message": "No AGENTS.md (or CLAUDE.md) found at the repo root. Agents have no orientation doc.",
        })


def check_stale_structure(root, state, findings):
    agents_path = find_agents_md(root)
    current = top_level_entries(root)
    baseline = set(state.get("reconciled_top_level", []))

    if "reconciled_top_level" not in state:
        # First run ever: adopt current structure as baseline silently so we
        # don't dump every pre-existing directory on a fresh install.
        state["reconciled_top_level"] = sorted(current)
        return

    new_entries = current - baseline
    if not new_entries or agents_path is None:
        return

    agents_text = read_text(agents_path)
    undocumented = sorted(e for e in new_entries if e not in agents_text)
    if undocumented:
        findings.append({
            "id": "undocumented_top_level",
            "severity": "high",
            "message": (
                "New top-level entries appeared but aren't mentioned in "
                + os.path.basename(agents_path)
                + ": " + ", ".join(undocumented)
            ),
        })


def check_bloated_rules(root, findings):
    rules_dir = os.path.join(root, ".cursor", "rules")
    if not os.path.isdir(rules_dir):
        return
    total_always_lines = 0
    for name in sorted(os.listdir(rules_dir)):
        if not name.endswith(".mdc"):
            continue
        path = os.path.join(rules_dir, name)
        text = read_text(path)
        lines = text.count("\n") + 1
        fm = parse_frontmatter(text) or {}
        always = fm.get("alwaysApply", "false").strip().lower() == "true"
        if always:
            total_always_lines += lines
            if lines > ALWAYS_RULE_LINE_WARN:
                findings.append({
                    "id": "bloated_always_rule",
                    "severity": "style",
                    "message": f".cursor/rules/{name} is alwaysApply and {lines} lines (>{ALWAYS_RULE_LINE_WARN}); trim or link out instead of loading it every session.",
                })
    if total_always_lines > TOTAL_ALWAYS_RULE_WARN:
        findings.append({
            "id": "always_rules_total_bloated",
            "severity": "style",
            "message": f"Total alwaysApply rule content is {total_always_lines} lines (>{TOTAL_ALWAYS_RULE_WARN}); every session pays this token cost.",
        })


def check_skills(root, findings):
    skill_dirs = ["skills", ".cursor/skills", "plugins"]
    for path in iter_files(root, skill_dirs, "SKILL.md"):
        rel = os.path.relpath(path, root)
        text = read_text(path)
        lines = text.count("\n") + 1
        fm = parse_frontmatter(text)
        if fm is None or not fm.get("name") or not fm.get("description"):
            findings.append({
                "id": "skill_missing_frontmatter",
                "severity": "style",
                "message": f"{rel} is missing required frontmatter (name/description).",
            })
        if lines > SKILL_MAX_LINES:
            findings.append({
                "id": "oversized_skill",
                "severity": "style",
                "message": f"{rel} is {lines} lines (>{SKILL_MAX_LINES}); split with progressive disclosure.",
            })


LINK_RE = re.compile(r"`([\w.\-/]+/[\w.\-/]*)`|\]\((\.{0,2}/?[\w.\-/]+)\)")


def looks_like_concrete_file_ref(ref):
    """Only treat refs with a file extension as real link targets.

    Bare directory mentions (`agents/`, `commands/`, `.agents/skills/`) show up
    constantly in prose as illustrative/optional-path examples, not as links to
    something that should exist - checking those would be mostly false
    positives. A trailing extension is a much stronger signal of "this is a
    concrete file this doc expects to exist".
    """
    last_segment = ref.rstrip("/").rsplit("/", 1)[-1]
    return "." in last_segment and not last_segment.startswith(".")


def check_broken_links(root, findings):
    for doc_name in ["AGENTS.md", "README.md"]:
        path = os.path.join(root, doc_name)
        if not os.path.isfile(path):
            continue
        text = read_text(path)
        seen = set()
        for match in LINK_RE.finditer(text):
            ref = match.group(1) or match.group(2)
            if not ref or ref in seen:
                continue
            seen.add(ref)
            if ref.startswith("http") or "://" in ref:
                continue
            if not looks_like_concrete_file_ref(ref):
                continue
            candidate = os.path.normpath(os.path.join(root, ref))
            if not candidate.startswith(os.path.normpath(root)):
                continue
            if not os.path.exists(candidate):
                findings.append({
                    "id": "broken_doc_link",
                    "severity": "high",
                    "message": f"{doc_name} references '{ref}', which doesn't exist on disk.",
                })


def collect_findings(root, state):
    findings = []
    check_missing_agents_md(root, findings)
    check_stale_structure(root, state, findings)
    check_bloated_rules(root, findings)
    check_skills(root, findings)
    check_broken_links(root, findings)
    return findings


def findings_hash(findings):
    ids = sorted(f["id"] + "|" + f["message"] for f in findings)
    return hashlib.sha256("\n".join(ids).encode("utf-8")).hexdigest()


def render_findings(findings, limit=MAX_FINDINGS_IN_MESSAGE):
    """Render a bounded list of finding messages, capping token cost even if a
    repo somehow accumulates dozens of findings (e.g. many broken links)."""
    shown = findings[:limit]
    lines = [f["message"] for f in shown]
    remaining = len(findings) - len(shown)
    if remaining > 0:
        lines.append(f"...and {remaining} more (run `scan_context_health.py report` for the full list).")
    return lines


def emit(payload):
    try:
        sys.stdout.write(json.dumps(payload, ensure_ascii=True))
        sys.stdout.flush()
    except Exception:
        pass


def mode_session_start(root):
    config = load_config(root)
    if not config["enabled"]:
        emit({})
        return

    _read_stdin = read_stdin_json()  # sessionStart payload; not currently needed
    _, state_file = state_paths(root)
    state = load_json(state_file, {})

    findings = collect_findings(root, state)
    save_json(state_file, state)  # persist first-run baseline even if no notice fires

    high = [f for f in findings if f["severity"] == "high"]
    if not high:
        emit({})
        return

    fp = findings_hash(high)
    now = time.time()
    debounce_seconds = float(config["debounce_hours"]) * 3600
    if (
        state.get("last_notified_hash") == fp
        and now - float(state.get("last_notified_at", 0)) < debounce_seconds
    ):
        emit({})
        return

    state["last_notified_hash"] = fp
    state["last_notified_at"] = now
    save_json(state_file, state)

    bullets = "\n".join(f"- {line}" for line in render_findings(high))
    context = (
        "[context-guardian] This repo's agent-facing docs may be out of date:\n"
        + bullets
        + "\nIf you make further structural changes, or the user asks to clean up/organize "
        "the project, consider invoking the context-guardian skill to reconcile AGENTS.md "
        "and related docs."
    )
    emit({"additional_context": context})


def mode_stop(root):
    config = load_config(root)
    if not config["enabled"]:
        emit({})
        return

    payload = read_stdin_json()
    if payload.get("status") != "completed":
        emit({})
        return
    if int(payload.get("loop_count", 0) or 0) > 0:
        emit({})
        return

    _, state_file = state_paths(root)
    state = load_json(state_file, {})
    findings = collect_findings(root, state)
    save_json(state_file, state)

    high = [f for f in findings if f["severity"] == "high"]
    if not high:
        emit({})
        return

    emit({
        "followup_message": (
            "context-guardian detected agent-context drift from this turn's changes "
            "(" + "; ".join(render_findings(high)) + "). "
            "Invoke the context-guardian skill now to reconcile AGENTS.md and related "
            "docs, then stop."
        )
    })


def mode_report(root):
    _, state_file = state_paths(root)
    state = load_json(state_file, {})
    findings = collect_findings(root, state)
    save_json(state_file, state)

    if not findings:
        print("No context-health findings.")
        return
    for f in findings:
        print(f"[{f['severity']}] {f['id']}: {f['message']}")


def mode_snapshot(root):
    _, state_file = state_paths(root)
    state = load_json(state_file, {})
    state["reconciled_top_level"] = sorted(top_level_entries(root))
    agents_path = find_agents_md(root)
    if agents_path:
        state["agents_md_hash"] = hashlib.sha256(read_text(agents_path).encode("utf-8")).hexdigest()
    state["last_snapshot_at"] = time.time()
    save_json(state_file, state)
    print("Snapshot saved.")


MODES = {
    "sessionStart": mode_session_start,
    "stop": mode_stop,
    "report": mode_report,
    "snapshot": mode_snapshot,
}


def main():
    mode = sys.argv[1] if len(sys.argv) > 1 else "report"
    handler = MODES.get(mode)
    root = project_dir()
    if handler is None:
        emit({})
        return
    try:
        handler(root)
    except Exception:
        # Fail open: hook modes must emit a valid empty envelope; report/snapshot
        # degrade to a harmless message rather than a stack trace.
        if mode in ("sessionStart", "stop"):
            emit({})
        else:
            print("context-guardian: internal error suppressed; no findings reported.")


if __name__ == "__main__":
    main()
