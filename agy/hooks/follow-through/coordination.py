"""AGY coordination & claim-provenance wrapper delegating to shared general/tools/_claim_provenance.py."""
import runpy
from pathlib import Path

_SHARED = runpy.run_path(str(Path(__file__).resolve().parents[3] / "general/tools/_claim_provenance.py"))

guidance = _SHARED["guidance"]
statements = _SHARED["statements"]


def dispatched(rows):
    turn = _SHARED["turn_from_agy"]("", rows)
    return _SHARED["dispatched"](turn)


def correction(request, rows, answer, bridge, cwd=""):
    return _SHARED["correction_agy"](request, rows, answer, bridge=bridge, cwd=cwd)
