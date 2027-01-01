"""Runs each scenario script in its own process. A scenario prints one PASS or FAIL line per check.

These are broad end-to-end checks of services, adapters (against stand-in servers), login and
voice. They never reach the network or a real provider.
"""

import re
import subprocess
import sys
from pathlib import Path

import pytest

SCENARIOS = Path(__file__).parent / "scenarios"
MINIMUM_CHECKS = {
    "service_flow": 45,
    "ollama_standin": 17,
    "runpod_adapter": 39,
    "lesson_rules_and_warmup": 9,
    "approval_flow": 22,
    "login": 20,
    "voice": 40,
}


@pytest.mark.parametrize("name", sorted(MINIMUM_CHECKS))
def test_scenario(name: str) -> None:
    run = subprocess.run(
        [sys.executable, "-I", str(SCENARIOS / f"{name}.py")],
        capture_output=True,
        text=True,
        timeout=600,
    )
    failed = [line for line in run.stdout.splitlines() if line.startswith("FAIL ")]
    passed = len(re.findall(r"^PASS ", run.stdout, flags=re.M))
    assert not failed, "\n".join(failed)
    assert run.returncode == 0, run.stderr[-800:]
    assert passed >= MINIMUM_CHECKS[name], f"only {passed} checks ran\n{run.stdout[-400:]}"
