# eval-verdict-rules

**Rule files decide. Not prompts, not YAML.**

A composite GitHub Action that reads an [eval-gate](https://github.com/aidless/eval-gate)
run directory and re-derives the ship/no-ship verdict from a JSON ruleset. Change a
threshold by editing JSON — not by editing YAML and cutting a release.

```yaml
- uses: aidless/eval-verdict-rules/action@main
  with:
    run-dir: eval-gate-runs/${{ github.run_id }}
    fail-on: fail        # block / fail / review / never
    strict: "true"       # also fail when rules and the stored verdict disagree
```

| exit | verdict |
|---:|---|
| 0 | PASS / REVIEW |
| 1 | FAIL |
| 2 | BLOCK |
| 3 | INCOMPLETE, missing files, unreadable rules, or `--strict` disagreement |
| 4 | the verdict is lighter than the caller's `fail-on` threshold |

**`fail-on: never` does not go silent.** It suppresses the exit code — that is what
the caller asked for — but a suppressed non-PASS verdict emits a `::warning::`
annotation naming what was suppressed. A gate that cannot decide must never look
like a clean pass, even when someone asked it not to block.

**Why 4 exists.** `fail-on: review` used to be a no-op: REVIEW's own exit code is 0,
and the threshold check returned that same 0, so the option looked implemented and
blocked nothing. A distinct code keeps every verdict code meaning exactly one thing.

**Why 3 exists.** Conflating "cannot decide" with "decided no" is how a gate that
crashed politely gets read as approval. INCOMPLETE also outranks BLOCK in the
severity ranking: deleting evidence must never make a verdict lighter.

## A run must identify itself, and its evidence must still match

Two producer-side obligations, enforced before any threshold runs:

1. **Identity fields are required.** `harness_version`, `thinking_budget`
   and `split` must be recorded in `run.json` (top level, or under
   `inputs` / `inputs.config`). Missing any of them makes the run
   **NOT_ASSESSED**: the gate reports INCOMPLETE (exit 3) and names the
   missing fields. A score produced by an unknown harness at an unknown
   thinking tier cannot be compared with anything, so judging it would
   be pretending to decide. The demo fixtures record
   `eval-gate-fixture/1.0.0` / `n/a-deterministic` / `demo-fixture`.
2. **Evidence must match its recorded hash.** `evidence_manifest` in
   `run.json` carries a sha256 per evidence file. Existence alone was
   not enough: replacing `summary.json` with different bytes kept the
   name, so a stale run could bless itself. The gate now recomputes
   each hash and reports mismatches as INCOMPLETE
   ("evidence hash mismatch (stale or tampered run)").

Both are covered by counter-fixtures in `action/selftest.py` (§2c/§2d):
tampered evidence and an identity-less PASS-shaped run both exit 3.

## The rules are data

`action/vendor/rules/verdict.json` holds thirteen ordered rules mapping eval-gate's
G1/G2/G3/G4/G5/G6/G8/G10 gates onto PASS / REVIEW / FAIL / INCOMPLETE / BLOCK:

```json
{"id": "V2-G2", "status": "block",
 "when": "record.overlap >= record.min_overlap and record.scorer_same and record.delta_ci_high <= 0 - record.max_regression"}
```

Expressions go through a whitelist AST walker — comparisons, booleans, arithmetic,
literals, and a fixed function set. No `eval`, no imports, no attribute writes. A
rules file cannot become code.

The loader refuses five classes of ruleset before anything runs:

1. a decision `amount` that reads `claim` (customer-asserted value)
2. a `when` naming a variable that does not exist (a typo would be silently always-false)
3. a ruleset whose last rule is not `"when": "true"` (not total)
4. a status outside `statuses`
5. a duplicate rule id

## Four gates, all of which have been made to fail on purpose

```
python3 action/selftest.py          # 38 passed, 1 skipped in this repo
python3 action/ci_check.py          # 10/10 fixtures vs the engineering truth
python3 action/simulate_action.py   # 8/8, the YAML shell block actually runs
python3 action/test_inputs.py       # 7/7, input/output contract
```

`selftest.py` covers: exit code follows the verdict (10 real run dirs), a stale
`verdict.json` cannot bless itself, INCOMPLETE is never quieter than BLOCK,
`--strict` catches a contradiction, the gate is driven by the rules and not by a
hard-coded expectation, a broken ruleset exits 3, a missing run dir exits 3, and
the action's own shell block executes.

The one SKIP is honest: this repo has only one copy of `engine.py`, so the
"vendored copy matches the lab original" drift check has nothing to compare. In
the parent lab it runs and passes. It is reported as SKIP, never as PASS.

## Fixtures

`fixtures/eval-gate-demo/` holds ten real run directories produced by

```
python3 -m eval_gate.cli demo --fixtures eval_gate/demo_data --out <here> --iterations 10000
```

Nine of them are the upstream demo scenarios; `p11_underpowered_pass` was added
here (run with `--min-pass 0.70`) because without it one of the twelve rules
never fires — see the parent lab's notes.

`action/expected.py` carries the expected verdict per fixture. It is deliberately
**not** read from each directory's `verdict.json`: `p5_missing_evidence` still
says PASS there, because the demo deletes an evidence file *after* writing it.

## Releasing

Tags are the contract. `@main` moves; `@v1` does not.

```
git tag -a v1 -m "v1: rules/verdict.json frozen for this major"
git push origin v1
```

A breaking change to the rules file (a renamed status, a rule that now fires
earlier) needs `v2`, not a silent edit under `v1` — a consumer pinned to `v1`
would start blocking runs it used to pass, with no change on their side.

## Credit

The verdict semantics, the gate names and the fixtures come from
[eval-gate](https://github.com/aidless/eval-gate). This repo only re-expresses
them as rules and puts them behind a second, independent implementation.
