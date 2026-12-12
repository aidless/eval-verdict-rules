"""facts.py — rebuild the gate's decision inputs from a run directory.

A run directory (what eval-gate writes) contains four things we care about:

    run.json             the inputs and their hashes, the config, the layers
    verdict.json         the numbers the gate actually produced
    evidence/*.jsonl     the per-item rows the numbers came from
    attribution.md       the human-readable blame table

This module turns that into the flat record the rule engine reads. It does NOT
recompute statistics — Wilson intervals and paired bootstrap stay where they
belong, in eval-gate. What it does recompute is *which evidence survived*, and
that is deliberate: a stored `verdict.json` can say PASS while the file it was
derived from has been deleted. Reading the manifest off disk is the only way to
see that.
"""
from __future__ import annotations

import hashlib
import json
import pathlib


class FactsError(Exception):
    pass


def _load_json(path: pathlib.Path) -> dict:
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError as exc:
        raise FactsError(f"missing required file: {path}") from exc
    except json.JSONDecodeError as exc:
        raise FactsError(f"{path} is not valid json: {exc}") from exc


def _gate(verdict: dict, gid: str) -> dict:
    for g in verdict.get("gates", []):
        if g.get("id") == gid:
            return g
    return {}


def extract(run_dir: pathlib.Path | str) -> tuple[dict, list[str]]:
    """Return (record, problems). problems is never swallowed — it becomes evidence."""
    run_dir = pathlib.Path(run_dir)
    problems: list[str] = []

    run = _load_json(run_dir / "run.json")
    verdict = _load_json(run_dir / "verdict.json")

    inputs = run.get("inputs") or {}
    config = inputs.get("config") or {}
    if not config:
        problems.append("run.json has no inputs.config; thresholds are unknown")

    # --- did the evidence survive? recomputed from the manifest on disk ---
    manifest = run.get("evidence_manifest") or {}
    missing: list[str] = []
    mismatched: list[str] = []
    for rel, expected_sha in manifest.items():
        evidence_path = run_dir / rel
        if not evidence_path.exists():
            missing.append(rel)
            continue
        # Existence is not survival: a replaced evidence file with the
        # same name is a stale run wearing a fresh verdict. The manifest
        # records sha256 per file precisely so this can be checked.
        if expected_sha:
            actual = hashlib.sha256(evidence_path.read_bytes()).hexdigest()
            if actual.lower() != str(expected_sha).lower():
                mismatched.append(rel)
    if missing:
        problems.append(f"evidence deleted: {', '.join(sorted(missing))}")
    if mismatched:
        problems.append(
            "evidence hash mismatch (stale or tampered run): "
            + ", ".join(sorted(mismatched)))

    # --- run identity: harness / thinking budget / split must be recorded ---
    def _identity(*values):
        for value in values:
            if value is not None and str(value).strip():
                return str(value).strip()
        return ""

    harness_version = _identity(
        run.get("harness_version"), run.get("harness"),
        inputs.get("harness_version"), inputs.get("harness"),
        config.get("harness_version"), config.get("harness"))
    thinking_budget = _identity(
        run.get("thinking_budget"), run.get("thinking"),
        inputs.get("thinking_budget"), inputs.get("thinking"),
        config.get("thinking_budget"), config.get("thinking"))
    split = _identity(
        run.get("split"), inputs.get("split"), config.get("split"))
    missing_identity = [
        name for name, value in (
            ("harness_version", harness_version),
            ("thinking_budget", thinking_budget),
            ("split", split),
        ) if not value
    ]
    if missing_identity:
        problems.append(
            "run identity incomplete: missing "
            + ", ".join(missing_identity)
            + "; this run is NOT_ASSESSED until the producer records them")

    # --- the numbers ---
    pm = verdict.get("primary_metric") or {}
    base = verdict.get("baseline") or {}
    delta = verdict.get("delta") or {}
    metrics = verdict.get("metrics") or {}

    ci95 = pm.get("ci95") or [None, None]
    dci95 = delta.get("ci95") or [None, None]
    if ci95[0] is None or dci95[0] is None:
        raise FactsError(f"{run_dir.name}: verdict.json has no usable intervals")

    g4 = _gate(verdict, "G4-tool-drift")
    g10 = _gate(verdict, "G10-scorer")
    drift_alarm = int(g4.get("observed") or 0) if g4.get("result") == "fail" else 0

    record = {
        "scenario": run.get("run_id") or run_dir.name,
        "n": pm.get("n", 0),
        "passes": pm.get("passes", 0),
        "baseline_n": base.get("n", 0),
        "baseline_passes": base.get("passes", 0),
        "ci_low": round(float(ci95[0]), 6),
        "ci_high": round(float(ci95[1]), 6),
        "ci_width": round(float(ci95[1]) - float(ci95[0]), 6),
        "delta": round(float(delta.get("value", 0.0)), 6),
        "delta_ci_low": round(float(dci95[0]), 6),
        "delta_ci_high": round(float(dci95[1]), 6),
        "delta_ci_width": round(float(dci95[1]) - float(dci95[0]), 6),
        "comparable": bool(delta.get("comparable", False)),
        "l1_cand": int(metrics.get("l1_failures_candidate", 0)),
        "l1_base": int(metrics.get("l1_failures_baseline", 0)),
        "drift_alarm": drift_alarm,
        "missing_evidence": 1 if (missing or mismatched) else 0,
        "evidence_hash_mismatch": 1 if mismatched else 0,
        "identity_complete": 0 if missing_identity else 1,
        "overlap": round(float(metrics.get("overlap", 0.0)), 6),
        "scorer_same": g10.get("result") == "pass",
        "min_pass": float(config.get("min_pass", 0.80)),
        "min_n": int(config.get("min_n", 400)),
        "max_ci_width": float(config.get("max_ci_width", 0.12)),
        "max_regression": float(config.get("max_regression", 0.03)),
        "min_overlap": float(config.get("min_overlap", 0.80)),
        "settled": False,
    }

    # the verdict the artifact claims — kept so the runner can compare, never used
    # as an input to the decision itself.
    record["_claimed_verdict"] = verdict.get("verdict")
    return record, problems
