"""Wrapper: the action-input checks ship as a script (action/test_inputs.py
prints PASS lines and a 7/7 summary). Run it as the test suite would."""

import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_action_inputs_script_passes():
    p = subprocess.run(
        [sys.executable, str(ROOT / "action" / "test_inputs.py")],
        capture_output=True,
        text=True,
        timeout=120,
        cwd=str(ROOT),
    )
    assert p.returncode == 0, p.stdout + p.stderr
    assert "7/7" in p.stdout
