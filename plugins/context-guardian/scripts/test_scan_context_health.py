#!/usr/bin/env python3
"""Empirical regression test for scan_context_health.py.

Run directly: python3 scripts/test_scan_context_health.py
Exits non-zero if any case fails.

Each test builds a throwaway temp repo, points CURSOR_PROJECT_DIR at it, and
invokes the real script as a subprocess (matching the actual hook contract)
rather than importing internals.
"""
import json
import os
import shutil
import subprocess
import sys
import tempfile

SCRIPT = os.path.join(os.path.dirname(__file__), "scan_context_health.py")


def run(root, mode, stdin_payload=None):
    env = dict(os.environ)
    env["CURSOR_PROJECT_DIR"] = root
    proc = subprocess.run(
        [sys.executable, SCRIPT, mode],
        input=stdin_payload if stdin_payload is not None else "",
        capture_output=True,
        text=True,
        timeout=10,
        env=env,
    )
    return proc


def write(path, content=""):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as fh:
        fh.write(content)


def make_repo():
    root = tempfile.mkdtemp(prefix="context-guardian-test-")
    return root


def case_missing_agents_md_flagged():
    root = make_repo()
    try:
        proc = run(root, "sessionStart", "{}")
        out = json.loads(proc.stdout or "{}")
        ok = "additional_context" in out and "missing_agents_md" not in out.get("additional_context", "")
        # message text doesn't include the id verbatim; check for the phrase instead
        ok = "additional_context" in out and "AGENTS.md" in out["additional_context"]
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_first_run_bootstrap_is_silent_for_structure():
    root = make_repo()
    try:
        write(os.path.join(root, "AGENTS.md"), "# Agents\nOnly src/ matters.\n")
        os.makedirs(os.path.join(root, "src"))
        os.makedirs(os.path.join(root, "newdir"))  # pre-existing, undocumented
        proc = run(root, "sessionStart", "{}")
        out = json.loads(proc.stdout or "{}")
        # No high-severity structural finding on the very first scan.
        ok = "undocumented_top_level" not in out.get("additional_context", "")
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_new_entry_after_baseline_is_flagged():
    root = make_repo()
    try:
        write(os.path.join(root, "AGENTS.md"), "# Agents\nOnly src/ matters.\n")
        os.makedirs(os.path.join(root, "src"))
        # Establish baseline (first scan).
        run(root, "sessionStart", "{}")
        # Introduce a new, undocumented top-level dir.
        os.makedirs(os.path.join(root, "widgets"))
        proc = run(root, "sessionStart", "{}")
        out = json.loads(proc.stdout or "{}")
        ok = "widgets" in out.get("additional_context", "")
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_manual_doc_fix_self_heals_without_snapshot():
    root = make_repo()
    try:
        write(os.path.join(root, "AGENTS.md"), "# Agents\nOnly src/ matters.\n")
        os.makedirs(os.path.join(root, "src"))
        run(root, "sessionStart", "{}")  # establish baseline
        os.makedirs(os.path.join(root, "newthing"))
        flagged = json.loads(run(root, "sessionStart", "{}").stdout or "{}")
        # Manually document it (no `snapshot` call) - should self-heal immediately.
        write(os.path.join(root, "AGENTS.md"), "# Agents\nOnly src/ matters.\nnewthing/ holds generated output.\n")
        healed = json.loads(run(root, "sessionStart", "{}").stdout or "{}")
        ok = "newthing" in flagged.get("additional_context", "") and healed == {}
        return ok, 0, ""
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_debounce_suppresses_repeat_notice():
    root = make_repo()
    try:
        # No AGENTS.md at all -> unconditional high-severity finding every scan,
        # but the second sessionStart within the debounce window should be quiet.
        proc1 = run(root, "sessionStart", "{}")
        out1 = json.loads(proc1.stdout or "{}")
        proc2 = run(root, "sessionStart", "{}")
        out2 = json.loads(proc2.stdout or "{}")
        ok = "additional_context" in out1 and out2 == {}
        return ok, proc2.returncode, proc2.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_stop_followup_once_then_quiet_via_loop_count():
    root = make_repo()
    try:
        proc1 = run(root, "stop", json.dumps({"status": "completed", "loop_count": 0}))
        out1 = json.loads(proc1.stdout or "{}")
        proc2 = run(root, "stop", json.dumps({"status": "completed", "loop_count": 1}))
        out2 = json.loads(proc2.stdout or "{}")
        ok = "followup_message" in out1 and out2 == {}
        return ok, proc2.returncode, proc2.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_stop_ignores_non_completed_status():
    root = make_repo()
    try:
        proc = run(root, "stop", json.dumps({"status": "aborted", "loop_count": 0}))
        out = json.loads(proc.stdout or "{}")
        ok = out == {}
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_snapshot_prevents_future_flag():
    root = make_repo()
    try:
        write(os.path.join(root, "AGENTS.md"), "# Agents\n")
        run(root, "sessionStart", "{}")  # establish baseline
        os.makedirs(os.path.join(root, "generated"))
        run(root, "snapshot")  # explicitly accept current structure, incl. new dir
        proc = run(root, "sessionStart", "{}")
        out = json.loads(proc.stdout or "{}")
        ok = "generated" not in out.get("additional_context", "")
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_disabled_config_silences_everything():
    root = make_repo()
    try:
        write(
            os.path.join(root, ".cursor", "context-guardian.config.json"),
            json.dumps({"enabled": False}),
        )
        proc = run(root, "sessionStart", "{}")
        out = json.loads(proc.stdout or "{}")
        ok = out == {}
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_bloated_always_rule_reported():
    root = make_repo()
    try:
        write(os.path.join(root, "AGENTS.md"), "# Agents\n")
        rule_body = "\n".join(f"line {i}" for i in range(100))
        write(
            os.path.join(root, ".cursor", "rules", "big.mdc"),
            f"---\nalwaysApply: true\n---\n{rule_body}\n",
        )
        proc = run(root, "report")
        ok = "bloated_always_rule" in proc.stdout
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_broken_link_reported():
    root = make_repo()
    try:
        write(os.path.join(root, "AGENTS.md"), "See `docs/missing.md` for details.\n")
        proc = run(root, "report")
        ok = "broken_doc_link" in proc.stdout
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_bare_directory_mention_not_flagged():
    root = make_repo()
    try:
        write(
            os.path.join(root, "AGENTS.md"),
            "Only create `agents/` or `commands/` if the plugin needs them; "
            "do not add root-level `.agents/skills/`.\n",
        )
        proc = run(root, "report")
        ok = "broken_doc_link" not in proc.stdout
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_valid_repo_reports_clean():
    root = make_repo()
    try:
        write(os.path.join(root, "AGENTS.md"), "# Agents\nNothing else here.\n")
        run(root, "sessionStart", "{}")  # establish baseline
        proc = run(root, "report")
        ok = "No context-health findings." in proc.stdout
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_many_findings_capped_in_message():
    root = make_repo()
    try:
        refs = " ".join(f"`docs/missing{i}.md`" for i in range(10))
        write(os.path.join(root, "AGENTS.md"), f"See {refs} for details.\n")
        proc = run(root, "sessionStart", "{}")
        out = json.loads(proc.stdout or "{}")
        ctx = out.get("additional_context", "")
        shown_bullets = ctx.count("- ")
        ok = "...and" in ctx and "more" in ctx and shown_bullets <= 6  # 5 findings + 1 "...and N more" bullet
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_atomic_write_leaves_no_tmp_files():
    root = make_repo()
    try:
        write(os.path.join(root, "AGENTS.md"), "# Agents\n")
        run(root, "sessionStart", "{}")
        run(root, "snapshot")
        state_dir = os.path.join(root, ".cursor", "context-guardian")
        leftovers = [f for f in os.listdir(state_dir) if f.startswith(".state-")]
        return len(leftovers) == 0, 0, str(leftovers)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_concurrent_invocations_never_produce_invalid_json():
    import concurrent.futures

    root = make_repo()
    try:
        write(os.path.join(root, "AGENTS.md"), "# Agents\n")

        def one_call(i):
            mode = "sessionStart" if i % 2 == 0 else "stop"
            payload = "{}" if mode == "sessionStart" else json.dumps({"status": "completed", "loop_count": 0})
            proc = run(root, mode, payload)
            return proc.stdout, proc.stderr

        with concurrent.futures.ThreadPoolExecutor(max_workers=20) as pool:
            results = list(pool.map(one_call, range(20)))

        bad = []
        for stdout, stderr in results:
            try:
                json.loads(stdout or "{}")
            except Exception:
                bad.append(stdout)
        return len(bad) == 0, 0, str(bad)
    finally:
        shutil.rmtree(root, ignore_errors=True)


def case_malformed_stdin_fails_open():
    root = make_repo()
    try:
        proc = run(root, "stop", "not json {")
        out = json.loads(proc.stdout or "{}")
        ok = out == {}
        return ok, proc.returncode, proc.stderr
    finally:
        shutil.rmtree(root, ignore_errors=True)


CASES = [
    ("missing AGENTS.md flagged in sessionStart", case_missing_agents_md_flagged),
    ("first-run bootstrap silent for pre-existing dirs", case_first_run_bootstrap_is_silent_for_structure),
    ("new undocumented dir flagged after baseline", case_new_entry_after_baseline_is_flagged),
    ("manual AGENTS.md fix self-heals without snapshot", case_manual_doc_fix_self_heals_without_snapshot),
    ("debounce suppresses repeat notice", case_debounce_suppresses_repeat_notice),
    ("stop followup fires once, then quiet via loop_count", case_stop_followup_once_then_quiet_via_loop_count),
    ("stop ignores non-completed status", case_stop_ignores_non_completed_status),
    ("snapshot prevents future flag", case_snapshot_prevents_future_flag),
    ("disabled config silences everything", case_disabled_config_silences_everything),
    ("bloated alwaysApply rule reported", case_bloated_always_rule_reported),
    ("broken doc link reported", case_broken_link_reported),
    ("bare directory mention not flagged as broken link", case_bare_directory_mention_not_flagged),
    ("many findings capped in injected message", case_many_findings_capped_in_message),
    ("atomic state write leaves no temp files", case_atomic_write_leaves_no_tmp_files),
    ("concurrent invocations never produce invalid JSON", case_concurrent_invocations_never_produce_invalid_json),
    ("clean repo reports no findings", case_valid_repo_reports_clean),
    ("malformed stdin fails open", case_malformed_stdin_fails_open),
]


def main():
    failures = []
    for desc, fn in CASES:
        ok, code, stderr = fn()
        status = "PASS" if ok else "FAIL"
        print(f"[{status}] {desc:55s} exit={code}")
        if not ok:
            failures.append((desc, stderr))

    if failures:
        print(f"\n{len(failures)}/{len(CASES)} cases FAILED:")
        for desc, stderr in failures:
            print(f"- {desc}\n  stderr: {stderr}")
        sys.exit(1)

    print(f"\nAll {len(CASES)} cases passed.")


if __name__ == "__main__":
    main()
