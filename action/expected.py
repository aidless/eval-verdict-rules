"""expected.py — the engineering truth, in one place.

Both `selftest.py` and `ci_check.py` compare the gate's exit code against this
table. It is deliberately NOT derived from the `verdict` field inside each
artifact: p5's stored verdict says PASS while its evidence has been deleted, and
a table read off the artifacts would bless that stale value.

The table was verified against eval-gate's own `verify_run()` by
`evals/crosscheck_evalgate.py` (10/10). If that crosscheck ever disagrees with
this file, the crosscheck wins and this file is wrong.
"""

TRUTH = {
    "p1_pass": "PASS",
    "p2_regression": "BLOCK",
    "p3_false_green": "FAIL",
    "p4_tool_drift": "BLOCK",
    "p5_missing_evidence": "INCOMPLETE",
    "p7_code_hidden": "REVIEW",
    "p8_rag_hard": "FAIL",
    "p9_tool_multiturn": "BLOCK",
    "p10_judge_calibration": "REVIEW",
    "p11_underpowered_pass": "REVIEW",
}

EXPECTED_EXIT = {"PASS": 0, "REVIEW": 0, "FAIL": 1, "BLOCK": 2, "INCOMPLETE": 3}
