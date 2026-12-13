"""Run independent small LP controls before the frozen physical-bound batch."""

import itertools
import json
import random
from fractions import Fraction
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from connectplay.periodic_capacity_highs import propose_bound_highs
from tools.run_periodic_bound_batch import main


def controls():
    reports = []
    counts = [[{0: 1, 1: 1}, {0: 1, 2: 1}], [{0: 1, 1: 1}, {0: 1, 2: 1}]]
    for name, threshold, expected in (("positive", 3, True), ("negative", 2, False)):
        result = propose_bound_highs(counts, 4, threshold)
        if result["meets_threshold"] is not expected:
            raise ValueError("real LP positive/negative control failed")
        if result["certificate"]["upper_bound"] != [3, 1]:
            raise ValueError("real LP did not recover the independently known bound")
        reports.append({"name": name, "result": result})
    sparse = propose_bound_highs(counts, 4, 3, minimize_weight=True)
    if (not sparse["meets_threshold"] or sparse["certificate"]["upper_bound"] != [3, 1]
            or sum(Fraction(*weight) for weight in sparse["certificate"]["weights"]) != 1):
        raise ValueError("secondary minimum-weight objective failed its actual bound control")
    reports.append({"name": "minimum_weight_positive", "result": sparse})
    # Fake solver claims impossible objectives, infeasibility, and nonfinite
    # weights. No solver status or objective may itself produce an exclusion.
    for name, native, expected in (
        ("forged_objective", SimpleNamespace(status=0, message="fake success", success=True,
                                             fun=-1000, x=[1., 0., 0., 0., -100., -100.]), False),
        ("infeasible_without_weights", SimpleNamespace(status=2, message="fake infeasible",
                                                        success=False, fun=None, x=None), False),
        ("nonfinite_weights", SimpleNamespace(status=0, message="fake success", success=True,
                                               fun=-1000, x=[float("nan")] * 6), False)):
        with patch("scipy.optimize.linprog", return_value=native):
            result = propose_bound_highs(counts, 4, 2)
        if result["meets_threshold"] is not expected:
            raise ValueError("untrusted floating response produced a false exclusion")
        reports.append({"name": name, "result": result})
    rng = random.Random(914286)
    assignments = 0
    for _case in range(24):
        sets = [[set(rng.sample(range(6), rng.randrange(1, 6))) for _ in range(3)]
                for _ in range(3)]
        result = propose_bound_highs([[{line: 1 for line in policy} for policy in kind]
                                       for kind in sets], 6, 6)
        if result["certificate"] is None:
            raise ValueError("small real LP control returned no bound")
        upper = Fraction(*result["certificate"]["upper_bound"])
        for choice in itertools.product(range(3), repeat=3):
            union = set().union(*(sets[kind][policy] for kind, policy in enumerate(choice)))
            assignments += 1
            if len(union) > upper:
                raise ValueError("exact recovered LP upper bound excludes an actual assignment")
    return {"verified": True, "real_solver_controls": reports,
            "random_actual_assignments_checked": assignments,
            "floating_results_never_accepted_as_proofs": True}


if __name__ == "__main__":
    result = controls()
    with Path("highs-controls.json").open("x") as stream:
        json.dump(result, stream, indent=2)
        stream.write("\n")
    print(json.dumps({"highs_controls_verified": True,
                      "random_actual_assignments_checked": result[
                          "random_actual_assignments_checked"]}), flush=True)
    main()
