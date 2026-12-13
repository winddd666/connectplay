import gzip
import hashlib
import json
from copy import deepcopy
from pathlib import Path

import pytest

from connectplay.raw_swap_transport import make_raw_question, verify_raw_question
from connectplay.swap_transport import independent_score


def example():
    root = Path(__file__).resolve().parents[1]
    path = (root / "certificates/defense-static-pairing-lp-v1/round11017-v1/geometry-001"
            / "problem.json.gz")
    raw = path.read_bytes()
    problem = json.loads(gzip.decompress(raw))
    release = root / "certificates/defense-local-capacity96-v1/releases/universe-000-capacity96-v1"
    targets = json.loads((release / "release.json").read_bytes())["targets"]
    return problem, hashlib.sha256(raw).hexdigest(), targets


def test_real_96_is_raw_objective_and_no_dual_claim():
    problem, sha, targets = example()
    question = make_raw_question(problem, sha, 0, targets, 2)
    verify_raw_question(question, problem, sha, 0, targets, 2)
    score = independent_score(question, targets)
    assert score["score"] == score["raw"] == 96
    assert question["threshold"] == 97 and question["dual_bound_claimed"] is False
    assert question["capacity_96_upper_bound_claimed"] is False


@pytest.mark.parametrize("change", ["weights", "threshold", "cells", "missing_line", "kind"])
def test_changed_raw_question_rejected(change):
    problem, sha, targets = example()
    question = deepcopy(make_raw_question(problem, sha, 0, targets, 2))
    if change == "weights":
        question["integer_weights"][0] = 2
    elif change == "threshold":
        question["threshold"] = 96
    elif change == "cells":
        question["cells"][0], question["cells"][1] = question["cells"][1], question["cells"][0]
    elif change == "missing_line":
        question["lines"].pop()
    else:
        question["kind"] = 1
    with pytest.raises(ValueError, match="raw question changed"):
        verify_raw_question(question, problem, sha, 0, targets, 2)
