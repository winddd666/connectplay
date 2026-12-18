from __future__ import annotations

import subprocess
import sys
from pathlib import Path


def test_h4star_helly_v2_zero_trust_suite() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    verifier = repo_root / "certificates" / "defense-g7-h4star-helly-v2" / "verify_all.py"
    out = subprocess.check_output([sys.executable, "-B", str(verifier)], text=True)
    assert "ALL 5 ZERO-TRUST V2 VERIFICATION CHECKS PASSED!" in out
