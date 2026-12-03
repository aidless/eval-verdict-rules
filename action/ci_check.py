"""ci_check.py — the step a pull request actually runs.

A PR gate has two different jobs and they must not be confused:

  * The action (`gate.py`) answers "may THIS run ship?" — one run in, one exit code.
  * This script answers "does the gate still behave?" — every fixture in, one
    table out, compared against the expected verdicts.

The second one must NOT require all fixtures to pass. Several of them are
deliberately bad runs (BLOCK, FAIL, INCOMPLETE); if the CI demanded exit 0 from
those, the only way to keep CI green would be to delete the bad samples.
"""
from __future__ import annotations

import json
import pathlib
import subprocess
import sys

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent
FIXTURES = LAB / "fixtures" / "eval-gate-demo"
SUMMARY = pathlib.Path("/tmp/verdict-ci.md")

sys.path.insert(0, str(HERE))
from expected import EXPECTED_EXIT, TRUTH  # noqa: E402


def main(argv=None) -> int:
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--rules", default=None, help="override the rules file")
    a = ap.parse_args(argv)
    rows, bad = [], []
    for d in sorted(FIXTURES.iterdir()):
        if not (d / "verdict.json").exists():
            continue
        cmd = [sys.executable, str(HERE / "gate.py"), "--run-dir", str(d)]
        if a.rules:
            cmd += ["--rules", a.rules]
        p = subprocess.run(cmd, capture_output=True, text=True)
        out = (p.stdout + p.stderr).strip()
        verdict = ""
        for line in out.splitlines():
            if line.startswith("verdict="):
                verdict = line.split("=", 1)[1].split()[0]
                break
        truth = TRUTH.get(d.name)
        if truth is None:
            rows.append((d.name, verdict or "<no verdict>", p.returncode, False))
            bad.append((d.name, "no expected verdict in action/expected.py", p.returncode, out))
            continue
        # two things must hold: the gate says what the truth table says, and its
        # exit code matches that verdict. Only checking one of them lets a gate
        # that always prints PASS with exit 0 pass the check.
        agrees = verdict == truth
        code_ok = p.returncode == EXPECTED_EXIT[truth]
        ok = agrees and code_ok
        rows.append((d.name, f"{verdict} (want {truth})", p.returncode, ok))
        if not ok:
            bad.append((d.name, truth, p.returncode, out))

    lines = ["## verdict-gate: 每个运行目录的判决", "",
             "| run | 判决（期望） | exit | 一致 |", "|---|---|---|---|"]
    for name, verdict, code, ok in rows:
        lines.append(f"| {name} | {verdict} | {code} | {'OK' if ok else 'MISMATCH'} |")
    SUMMARY.write_text("\n".join(lines) + "\n", encoding="utf-8")

    for name, verdict, code, ok in rows:
        print(f"  [{'PASS' if ok else 'FAIL'}] {name:<24} {verdict:<11} exit={code}")
    print(f"\n{len(rows) - len(bad)}/{len(rows)} 与预期一致（预期来自工程事实，不是夹具自报）")
    if bad:
        for name, verdict, code, out in bad:
            print(f"\n{name}: expected exit != {code}\n{out}")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] if len(sys.argv) > 1 else None))
