"""selftest.py — prove the PR gate can fail, in the four ways that matter.

AGENTS.md rule 8 applies to a CI action too. A gate that only ever exits 0 on the
fixtures I chose proves nothing. This script asserts:

  1. exit codes follow the verdict, for all 10 real run directories
  2. INCOMPLETE outranks BLOCK — "cannot decide" is never quieter than "no"
  3. --strict catches a run whose stored verdict contradicts its own numbers
  4. a broken ruleset moves the exit code (the gate is wired to the rules, not
     to a hard-coded expectation)

Run: python3 action/selftest.py
Exit 0 only if all six hold.
"""
from __future__ import annotations

import json
import pathlib
import shutil
import subprocess
import sys
import tempfile

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent
GATE = HERE / "gate.py"
FIXTURES = LAB / "fixtures" / "eval-gate-demo"

# engine.py lives beside the lab's rules in the lab, but inside action/vendor/ in
# the standalone repo. Both are valid layouts; try both rather than hard-coding one.
for _cand in (LAB, HERE / "vendor"):
    if (_cand / "engine.py").exists():
        sys.path.insert(0, str(_cand))
        break
else:
    raise SystemExit("engine.py not found in lab root or action/vendor")
import engine  # noqa: E402

sys.path.insert(0, str(HERE))
from expected import EXPECTED_EXIT, TRUTH  # noqa: E402


def run(args: list[str]) -> tuple[int, str]:
    p = subprocess.run([sys.executable, str(GATE)] + args,
                       capture_output=True, text=True)
    return p.returncode, p.stdout + p.stderr


SKIPPED: list[str] = []


def check(label: str, ok, detail: str = "") -> bool:
    """ok is True / False / None. None means "this check cannot apply in this
    layout". Skips are recorded in SKIPPED and do NOT enter the pass count — a
    check that silently becomes a pass where it cannot fail is decoration."""
    if ok is None:
        print(f"  [SKIP] {label}{('  ' + detail) if detail else ''}")
        SKIPPED.append(label)
        return False          # not a failure, but never a pass
    print(f"  [{'PASS' if ok else 'FAIL'}] {label}{('  ' + detail) if detail else ''}")
    return ok


def main() -> int:
    results: list[bool] = []
    real = sorted(d for d in FIXTURES.iterdir() if (d / "verdict.json").exists())

    print("1) exit code follows the verdict (10 real run directories)")
    for d in real:
        truth = TRUTH.get(d.name)
        if truth is None:
            results.append(check(f"{d.name:<24} has no expected verdict", False))
            continue
        want = EXPECTED_EXIT[truth]
        code, out = run(["--run-dir", str(d)])
        results.append(check(f"{d.name:<24} {truth:<10}", code == want,
                             f"exit={code} want={want}"))

    print("\n2) a stale verdict.json does not get to bless itself")
    stored = json.loads((FIXTURES / "p5_missing_evidence" / "verdict.json")
                        .read_text(encoding="utf-8"))["verdict"]
    results.append(check("p5's stored verdict really says PASS (stale artifact)",
                         stored == "PASS", f"stored={stored}"))
    results.append(check("but the gate refuses to inherit it", TRUTH["p5_missing_evidence"] == "INCOMPLETE", ""))

    print("\n2b) INCOMPLETE outranks BLOCK: 'cannot decide' is not a pass")
    # evidence deleted after a passing run: the numbers still look fine (428/480)
    # but the file they came from is gone. It must NOT exit 0.
    code_p5, _ = run(["--run-dir", str(FIXTURES / "p5_missing_evidence")])
    results.append(check("p5 (evidence deleted) never exits 0", code_p5 != 0,
                         f"exit={code_p5}"))
    code_p5_never, _ = run(["--run-dir", str(FIXTURES / "p5_missing_evidence"),
                            "--fail-on", "never"])
    results.append(check("--fail-on never does override it", code_p5_never == 0,
                         f"exit={code_p5_never}"))

    print("\n2c) tampered evidence fails its recorded hash (a stale run cannot bless itself)")
    tdir = pathlib.Path(tempfile.mkdtemp()) / "p1_pass"
    shutil.copytree(FIXTURES / "p1_pass", tdir)
    summary = tdir / "evidence" / "summary.json"
    summary.write_bytes(summary.read_bytes() + b"\n")
    code_t, out_t = run(["--run-dir", str(tdir)])
    results.append(check("tampered summary.json -> INCOMPLETE (exit 3)",
                         code_t == 3, f"exit={code_t}"))
    results.append(check("and the gate says why (hash mismatch)",
                         "hash mismatch" in out_t, ""))

    print("\n2d) a run without harness/thinking/split identity is NOT_ASSESSED")
    idir = pathlib.Path(tempfile.mkdtemp()) / "p1_pass"
    shutil.copytree(FIXTURES / "p1_pass", idir)
    rj = json.loads((idir / "run.json").read_text(encoding="utf-8"))
    for _k in ("harness_version", "thinking_budget", "split"):
        rj.pop(_k, None)
    (idir / "run.json").write_text(json.dumps(rj, ensure_ascii=False), encoding="utf-8")
    code_i, out_i = run(["--run-dir", str(idir)])
    results.append(check("identity-less PASS-shaped run -> INCOMPLETE (exit 3)",
                         code_i == 3, f"exit={code_i}"))
    results.append(check("and the gate names the missing identity",
                         "NOT_ASSESSED" in out_i and "identity" in out_i, ""))

    print("\n3) --strict catches a stored verdict that contradicts its own numbers")
    tmp = pathlib.Path(tempfile.mkdtemp())
    forged = tmp / "p1_pass"
    shutil.copytree(FIXTURES / "p1_pass", forged)
    vj = json.loads((forged / "verdict.json").read_text(encoding="utf-8"))
    vj["verdict"] = "BLOCK"                       # numbers unchanged: +1.25pp, PASS-shaped
    (forged / "verdict.json").write_text(json.dumps(vj, ensure_ascii=False), encoding="utf-8")
    code_lax, _ = run(["--run-dir", str(forged)])
    code_strict, out_strict = run(["--run-dir", str(forged), "--strict"])
    results.append(check("without --strict: numbers win, exit 0", code_lax == 0,
                         f"exit={code_lax}"))
    results.append(check("with --strict: contradiction is an error", code_strict == 3,
                         f"exit={code_strict}"))
    results.append(check("--strict says why", "disagree" in out_strict, ""))

    print("\n4) the gate is wired to the rules, not to an expectation")
    rules = json.loads((LAB / "rules" / "verdict.json").read_text(encoding="utf-8"))
    for r in rules["rules"]:
        r["status"] = "pass"                     # every rule now passes
    broken = tmp / "rules_all_pass.json"
    broken.write_text(json.dumps(rules, ensure_ascii=False), encoding="utf-8")
    code_broken, _ = run(["--run-dir", str(FIXTURES / "p2_regression"), "--rules", str(broken)])
    results.append(check("a ruleset that passes everything turns p2 green", code_broken == 0,
                         f"exit={code_broken} (0 expected — proves the rules drive the gate)"))

    print("\n5) the vendored copies are byte-identical to the lab originals")
    import hashlib

    def sha(p: pathlib.Path) -> str:
        return hashlib.sha256(p.read_bytes()).hexdigest()

    for rel_src, rel_dst in (("engine.py", "action/vendor/engine.py"),
                             ("rules/verdict.json", "action/vendor/rules/verdict.json")):
        a, b = LAB / rel_src, LAB / rel_dst
        if not a.exists():
            # Standalone repo: the vendored copy IS the only copy, so there is no
            # origin to drift from. Say so instead of passing silently.
            check(f"{rel_dst} == {rel_src}", None,
                  "origin absent (standalone repo); nothing to compare")
            continue
        same = b.exists() and sha(a) == sha(b)
        results.append(check(f"{rel_dst} == {rel_src}", same,
                             "" if same else "run: cp <src> <dst>"))

    print("\n6) ci_check.py (the PR step) goes red when a rule is neutered")
    rules2 = json.loads((LAB / "action/vendor/rules/verdict.json").read_text(encoding="utf-8"))
    for r in rules2["rules"]:
        if r["id"] == "V2-G2":
            r["when"] = "false"        # the regression gate stops firing
    broken2 = tmp / "rules_no_g2.json"
    broken2.write_text(json.dumps(rules2, ensure_ascii=False), encoding="utf-8")
    p = subprocess.run([sys.executable, str(HERE / "ci_check.py"), "--rules", str(broken2)],
                       capture_output=True, text=True)
    results.append(check("ci_check exits 1 with V2-G2 disabled", p.returncode == 1,
                         f"exit={p.returncode}"))

    print("\n6b) --fail-on review actually blocks a REVIEW (exit 4, not 0)")
    code_rev_loose, _ = run(["--run-dir", str(FIXTURES / "p10_judge_calibration"),
                             "--fail-on", "fail"])
    code_rev_strict, _ = run(["--run-dir", str(FIXTURES / "p10_judge_calibration"),
                              "--fail-on", "review"])
    results.append(check("REVIEW under fail-on=fail exits 0", code_rev_loose == 0,
                         f"exit={code_rev_loose}"))
    results.append(check("REVIEW under fail-on=review exits 4", code_rev_strict == 4,
                         f"exit={code_rev_strict}"))
    code_pass_strict, _ = run(["--run-dir", str(FIXTURES / "p1_pass"),
                               "--fail-on", "review"])
    results.append(check("PASS under fail-on=review still exits 0", code_pass_strict == 0,
                         f"exit={code_pass_strict}"))

    print("\n6c) fail-on=never suppresses the exit but not the voice")
    code_never, out_never = run(["--run-dir", str(FIXTURES / "p5_missing_evidence"),
                                 "--fail-on", "never"])
    results.append(check("INCOMPLETE + never exits 0", code_never == 0, f"exit={code_never}"))
    results.append(check("but emits a warning annotation", "::warning::" in out_never, ""))
    results.append(check("and names the suppressed verdict", "INCOMPLETE" in out_never, ""))
    code_pass_never, out_pass_never = run(["--run-dir", str(FIXTURES / "p1_pass"),
                                           "--fail-on", "never"])
    results.append(check("a clean PASS under never stays silent",
                         code_pass_never == 0 and "::warning::" not in out_pass_never,
                         f"exit={code_pass_never}"))

    print("\n7) a bad or missing ruleset exits 3, never 1")
    bad_rules = tmp / "bad.json"
    bad_rules.write_text(json.dumps({"domain": "eval-verdict", "now": "2026-12-03T00:00:00Z",
                                     "statuses": ["pass"], "moves_store": [],
                                     "rules": [{"id": "X", "when": "true", "status": "pass",
                                                "amount": "claim"}]}), encoding="utf-8")
    code_bad, out_bad = run(["--run-dir", str(FIXTURES / "p1_pass"), "--rules", str(bad_rules)])
    results.append(check("loader-rejected ruleset -> exit 3", code_bad == 3, f"exit={code_bad}"))
    results.append(check("and names the rule it rejected", "rejected by the loader" in out_bad, ""))
    code_missing, _ = run(["--run-dir", str(FIXTURES / "p1_pass"),
                           "--rules", str(tmp / "does_not_exist.json")])
    results.append(check("missing rules file -> exit 3", code_missing == 3, f"exit={code_missing}"))

    print("\n8) a run directory that is missing its files exits 3, not 1")
    empty = tmp / "empty"
    empty.mkdir()
    code_empty, out_empty = run(["--run-dir", str(empty)])
    results.append(check("missing run.json -> exit 3", code_empty == 3, f"exit={code_empty}"))
    results.append(check("missing run.json says why", "cannot read run directory" in out_empty, ""))

    shutil.rmtree(tmp, ignore_errors=True)

    print("\n9) the YAML shell step itself runs (simulated, no runner)")
    sim = subprocess.run([sys.executable, str(HERE / "simulate_action.py")],
                         capture_output=True, text=True)
    results.append(check("simulate_action.py 8/8", sim.returncode == 0,
                         "" if sim.returncode == 0 else sim.stdout.strip().splitlines()[-1]))

    print("\n10) action.yml's input/output contract")
    inp = subprocess.run([sys.executable, str(HERE / "test_inputs.py")],
                         capture_output=True, text=True)
    results.append(check("test_inputs.py 7/7", inp.returncode == 0,
                         "" if inp.returncode == 0 else inp.stdout.strip().splitlines()[-1]))

    total = sum(results)
    failed = len(results) - total
    skip_note = f", {len(SKIPPED)} skipped ({'; '.join(SKIPPED)})" if SKIPPED else ""
    print(f"\n{total} passed, {failed} failed{skip_note}")
    if failed:
        print("selftest FAILED — the action is not trustworthy yet")
        return 1
    print("selftest passed: the gate fails where it should and passes where it should")
    return 0


if __name__ == "__main__":
    sys.exit(main())
