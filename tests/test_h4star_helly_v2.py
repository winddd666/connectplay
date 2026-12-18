from __future__ import annotations

import subprocess
import sys
import unittest
from pathlib import Path


def test_h4star_helly_v2_zero_trust_suite() -> None:
    repo_root = Path(__file__).resolve().parents[1]
    verifier = repo_root / "certificates" / "defense-g7-h4star-helly-v2" / "verify_all.py"
    out = subprocess.check_output([sys.executable, "-B", str(verifier)], text=True)
    assert "ALL 12 ZERO-TRUST V2 VERIFICATION CHECKS PASSED!" in out


class TestH4StarHellyV2(unittest.TestCase):
    def test_zero_trust_v2_suite(self) -> None:
        test_h4star_helly_v2_zero_trust_suite()


if __name__ == "__main__":
    unittest.main()
