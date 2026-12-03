"""gate.py — the PR-facing entry point.

Reads one eval-gate run directory, rebuilds the decision inputs from disk, applies
rules/verdict.json, and exits with a code a workflow can act on:

    0   PASS or REVIEW      (REVIEW only when --fail-on review is not set)
    1   FAIL / INCOMPLETE    the run is not shippable, with a reason
    2   BLOCK                shipping this would be a regression or a safety/tool hole
    3   the harness itself could not decide (missing files, unreadable json)

Exit 3 is separate on purpose. A workflow that treats "could not decide" the same
as "decided no" will one day merge a change because the gate crashed politely.

--strict also requires the rule engine's verdict to AGREE with the verdict stored
in the run directory. Disagreement means one of the two implementations changed
semantics without the other — that is a failure of the gate, not of the change.
"""
from __future__ import annotations

import argparse
import json
import pathlib
import sys

HERE = pathlib.Path(__file__).resolve().parent
LAB = HERE.parent

# The action ships its own copy of engine.py and rules/verdict.json under
# action/vendor/, because a GitHub action checkout only guarantees the action's
# own directory. The copies are kept byte-identical to the lab's by
# action/selftest.py part 6 — drift there would mean the CI gate is judging by
# rules nobody edited.
VENDOR = HERE / "vendor"
sys.path.insert(0, str(VENDOR))
sys.path.insert(0, str(HERE))

import engine  # noqa: E402  (from vendor/)
import facts  # noqa: E402

DEFAULT_RULES = VENDOR / "rules" / "verdict.json"

# Severity ranking, used to compare a verdict against --fail-on.
# INCOMPLETE ranks above BLOCK: "I cannot decide" must never be quieter than
# "decided no", or a crashed gate looks like a clean pass.
RANK = {"pass": 0, "review": 1, "fail": 2, "block": 3, "incomplete": 4, "error": 5}
EXIT_FOR = {"pass": 0, "review": 0, "fail": 1, "block": 2, "incomplete": 3, "error": 3}

# Exit 4 is not a verdict. It means "the verdict is lighter than the threshold
# this caller set". Without it, `--fail-on review` could never block: REVIEW's
# own exit code is 0, and the threshold check returned that same 0. The option
# looked implemented and did nothing.
EXIT_BY_POLICY = 4
VERDICT_NAME = {"pass": "PASS", "review": "REVIEW", "fail": "FAIL",
                "incomplete": "INCOMPLETE", "block": "BLOCK", "error": "ERROR",
                "rejected": "REJECTED"}


def decide(run_dir: pathlib.Path, rules_path: pathlib.Path) -> dict:
    record, problems = facts.extract(run_dir)
    rs = engine.load(rules_path)
    out = rs.decide("verdict", record["scenario"], None, {record["scenario"]: record})
    return {"status": out["status"], "rule": out["rule"], "reason": out["reason"],
            "why": out["reason"].split(": ", 1)[-1],
            "claimed": record.get("_claimed_verdict"), "problems": problems,
            "record": record}


def main(argv=None) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--run-dir", required=True, help="eval-gate output directory")
    ap.add_argument("--rules", default=str(DEFAULT_RULES))
    # NOTE: default is `fail`, which is STRICTER than eval-gate's own action
    # (`fail-on: block`). A FAIL verdict means the run is below the absolute
    # floor; letting that merge is the exact thing this gate exists to stop.
    ap.add_argument("--fail-on", default="fail", choices=["block", "fail", "review", "never"])
    ap.add_argument("--strict", action="store_true",
                    help="also fail when the engine's verdict disagrees with verdict.json")
    ap.add_argument("--json", action="store_true")
    a = ap.parse_args(argv)

    run_dir = pathlib.Path(a.run_dir)
    rules_path = pathlib.Path(a.rules)
    if not rules_path.is_file():
        print(f"::error::rules file not found: {rules_path}")
        return 3
    try:
        res = decide(run_dir, rules_path)
    except facts.FactsError as exc:
        print(f"::error::cannot read run directory: {exc}")
        return 3
    except engine.RuleError as exc:
        # a broken ruleset must not look like a decision: exit 3, not 1
        print(f"::error::ruleset rejected by the loader: {exc}")
        return 3

    name = VERDICT_NAME.get(res["status"], res["status"].upper())
    claimed = res["claimed"]
    disagree = claimed is not None and claimed != name

    if a.json:
        print(json.dumps({k: res[k] for k in ("status", "rule", "why", "claimed", "problems")},
                         ensure_ascii=False, indent=2))
    else:
        rec = res["record"]
        # A verdict without its reason is a verdict nobody can act on. The rule id
        # says WHERE it came from; the description says WHY.
        print(f"verdict={name} rule={res['rule']} "
              f"pass={rec['passes']}/{rec['n']} ci=[{rec['ci_low']:.4f},{rec['ci_high']:.4f}] "
              f"delta={rec['delta']:+.4f}")
        print(f"  why: {res['why']}")
        for p in res["problems"]:
            print(f"  note: {p}")
        if disagree:
            print(f"  note: verdict.json says {claimed}; engine says {name}")

    # --- fail-on policy: compare severity against the threshold ---
    if a.fail_on == "never":
        # `never` is the caller saying "do not block me". That is their call, but a
        # gate that cannot decide must not go quiet about it: a crashed run plus
        # `never` would otherwise look exactly like a clean pass.
        if res["status"] != "pass":
            print(f"::warning::fail-on=never suppressed a {name} verdict "
                  f"({res['rule']}); this run was NOT judged clean")
        return 0
    threshold = {"review": RANK["review"], "fail": RANK["fail"], "block": RANK["block"]}[a.fail_on]
    rank = RANK.get(res["status"], 5)      # unknown status ranks worst
    if rank >= threshold:
        code = EXIT_FOR.get(res["status"], 3)
        # If the verdict's own code is 0 but the caller asked to be blocked by it,
        # say so with a distinct code rather than pretending it was a FAIL.
        return code if code != 0 else EXIT_BY_POLICY

    if a.strict and disagree:
        print(f"::error::engine and verdict.json disagree ({name} vs {claimed})")
        return 3
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:] if len(sys.argv) > 1 else None))
