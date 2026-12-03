"""simulate_action.py — run action.yml's shell block locally, without a runner.

The YAML is the part of a composite action that no unit test normally touches:
you only find out it is broken when a pull request runs it. This script extracts
the `run:` block, substitutes `github.action_path`, sets the same environment
variables a runner would set (GITHUB_OUTPUT / GITHUB_STEP_SUMMARY), and executes
it with bash.

What it proves that gate.py's own tests cannot: the outputs land in GITHUB_OUTPUT
with the right names, the step summary is written, and the exit code survives the
`| tee` pipeline (PIPESTATUS is easy to get wrong).
"""
from __future__ import annotations

import os
import pathlib
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent
ACTION = HERE / "action.yml"


def extract_run_block() -> str:
    text = ACTION.read_text(encoding="utf-8")
    if "      run: |" not in text:
        raise SystemExit("action.yml has no `run: |` step")
    block = text.split("      run: |", 1)[1]
    out = []
    for line in block.splitlines():
        if line.startswith("        "):
            out.append(line[8:])
        elif not line.strip():
            out.append("")
        elif line.startswith("      ") or line.startswith("runs:"):
            break
        else:
            break
    script = "\n".join(out)
    for token, value in (
        ("${{ github.action_path }}", str(HERE.resolve())),
        ("${{ inputs.run-dir }}", ""),
        ("${{ inputs.rules }}", ""),
        ("${{ inputs.fail-on }}", ""),
        ("${{ inputs.strict }}", ""),
    ):
        script = script.replace(token, value)
    return script


def simulate(script: str, *, run_dir: str, rules: str = "", fail_on: str = "fail",
             strict: str = "true") -> tuple[int, dict[str, str], str]:
    tmp = pathlib.Path(tempfile.mkdtemp())
    out_path, sum_path = tmp / "out.txt", tmp / "summary.md"
    env = dict(os.environ, GITHUB_OUTPUT=str(out_path), GITHUB_STEP_SUMMARY=str(sum_path),
               RUN_DIR=run_dir, RULES_INPUT=rules, FAIL_ON=fail_on, STRICT=strict)
    sh = tmp / "step.sh"
    sh.write_text("#!/bin/bash\n" + script, encoding="utf-8")
    proc = subprocess.run(["bash", str(sh)], capture_output=True, text=True, env=env)
    outputs = {}
    if out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            if "=" in line:
                k, v = line.split("=", 1)
                outputs[k] = v
    summary = sum_path.read_text(encoding="utf-8") if sum_path.exists() else ""
    return proc.returncode, outputs, summary


def main() -> int:
    script = extract_run_block()
    cases = [
        # label, run_dir, fail_on, strict, expected exit, expected verdict
        ("PASS fixture",        str(LAB / "fixtures/eval-gate-demo/p1_pass"), "fail", "true", 0, "PASS"),
        ("BLOCK fixture",       str(LAB / "fixtures/eval-gate-demo/p2_regression"), "fail", "true", 2, "BLOCK"),
        ("FAIL fixture",        str(LAB / "fixtures/eval-gate-demo/p3_false_green"), "fail", "true", 1, "FAIL"),
        ("INCOMPLETE fixture",  str(LAB / "fixtures/eval-gate-demo/p5_missing_evidence"), "fail", "true", 3, "INCOMPLETE"),
        ("REVIEW, fail-on block", str(LAB / "fixtures/eval-gate-demo/p10_judge_calibration"), "block", "true", 0, "REVIEW"),
        ("BLOCK, fail-on never",  str(LAB / "fixtures/eval-gate-demo/p2_regression"), "never", "true", 0, "BLOCK"),
        ("missing run-dir",     "/nonexistent-does-not-exist", "fail", "true", 3, "ERROR"),
        ("missing rules",       str(LAB / "fixtures/eval-gate-demo/p1_pass"), "fail", "true", 3, "ERROR"),
    ]
    ok = 0
    for label, run_dir, fail_on, strict, want_code, want_verdict in cases:
        rules = "" if label != "missing rules" else "/nonexistent-rules.json"
        code, outputs, summary = simulate(script, run_dir=run_dir, rules=rules,
                                          fail_on=fail_on, strict=strict)
        verdict = outputs.get("verdict", "<absent>")
        good = code == want_code and verdict == want_verdict
        ok += good
        print(f"  [{'PASS' if good else 'FAIL'}] {label:<24} exit={code} want={want_code}  "
              f"verdict={verdict} want={want_verdict}")
        if good:
            # only check the summary on a run that was supposed to produce one
            if want_verdict != "ERROR" and "判决" not in summary:
                print("        note: step summary was not written")
                ok -= 1
    print(f"\n{ok}/{len(cases)}")
    return 0 if ok == len(cases) else 1


if __name__ == "__main__":
    sys.exit(main())
