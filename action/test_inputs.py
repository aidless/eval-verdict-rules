"""test_inputs.py — every declared input must be consumed, and vice versa.

The `comment` input was declared in action.yml and read by nothing. A user would
set `comment: true`, see no comment, and conclude the action was broken — or
worse, conclude the *gate* was broken. A declared-but-dead input is a silent
defect of exactly the kind this lab exists to catch.

This test parses action.yml as YAML and checks both directions:

  declared -> used     every `inputs.X` appears in the run block or in `with:`
  used -> declared     every `inputs.X` referenced is declared

It also checks the outputs: each `outputs.X.value` must point at a step that
exists in the same file, so a renamed step id cannot silently kill an output.
"""
from __future__ import annotations

import pathlib
import re
import sys

HERE = pathlib.Path(__file__).resolve().parent
ACTION = HERE / "action.yml"


def load() -> dict:
    try:
        import yaml
    except ImportError:  # pragma: no cover
        print("SKIP: pyyaml not installed", file=sys.stderr)
        raise SystemExit(0)
    return yaml.safe_load(ACTION.read_text(encoding="utf-8"))


def main() -> int:
    doc = load()
    body = ACTION.read_text(encoding="utf-8")
    declared_in = set((doc.get("inputs") or {}))
    declared_out = set((doc.get("outputs") or {}))

    # what the run block and any `with:` references actually read
    referenced = set(re.findall(r"inputs\.([A-Za-z0-9_-]+)", body))
    step_ids = set(re.findall(r"^\s+- id:\s*([A-Za-z0-9_-]+)", body, re.M))
    out_refs = set(re.findall(r"steps\.([A-Za-z0-9_-]+)\.outputs", body))

    results = []

    def check(label: str, ok: bool, detail: str = "") -> None:
        print(f"  [{'PASS' if ok else 'FAIL'}] {label}" + (f"  {detail}" if detail else ""))
        results.append(ok)

    dead = declared_in - referenced
    check("no declared-but-dead input", not dead,
          f"unused: {sorted(dead)}" if dead else f"{len(declared_in)} inputs all consumed")

    undeclared = referenced - declared_in
    check("no referenced-but-undeclared input", not undeclared,
          f"missing: {sorted(undeclared)}" if undeclared else "")

    check("every declared input has a description",
          all((doc["inputs"][k] or {}).get("description") for k in declared_in))

    check("every output points at a real step", out_refs <= step_ids,
          f"dangling: {sorted(out_refs - step_ids)}" if out_refs - step_ids else
          f"steps: {sorted(step_ids)}")

    # Each output maps to its own `value:`; several may point at the same step,
    # so count per-output rather than counting distinct step references.
    wired = [k for k, v in (doc.get("outputs") or {}).items()
             if (v or {}).get("value")]
    check("every output has a value expression", len(wired) == len(declared_out),
          f"declared {len(declared_out)}, wired {len(wired)}")
    dangling_out = [k for k, v in (doc.get("outputs") or {}).items()
                    if not re.search(r"steps\.\w+\.outputs\.", str((v or {}).get("value", "")))]
    check("every output value references a step output", not dangling_out,
          f"dangling: {dangling_out}" if dangling_out else "")

    check("required input is marked required",
          any((v or {}).get("required") is True for v in (doc.get("inputs") or {}).values()))

    total = sum(results)
    print(f"\n{total}/{len(results)}")
    return 0 if total == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
