"""Cold-replay the twelve-cell frontier and derive its global density bound."""

import argparse
import hashlib
import json
from fractions import Fraction
from pathlib import Path

from connectplay.constrained_capacity import verify_constrained_result
from connectplay.game import DIRECTIONS
from connectplay.immutable_records import read_record, write_record

ROOT = Path(__file__).resolve().parents[1]
DEPLOYMENTS = (
    ("deployment-v2", "remote-run-v2"),
    ("deployment-v3", "remote-run-v3"),
    ("deployment-v4", "remote-run-v4"),
)
CELLS = [[x + y, y] for y in range(3) for x in range(4)]


def expected_constraints(name):
    parts = name.split("-")
    if parts == ["axis", "37"]:
        return [{"name": "axis", "directions": [0, 1], "minimum": 37}]
    if len(parts) == 2 and parts[0] == "total":
        return [{"name": "total", "directions": [0, 1, 2, 3],
                 "minimum": int(parts[1])}]
    if len(parts) == 4 and parts[0] == "total" and parts[2] == "axis":
        return [
            {"name": "total", "directions": [0, 1, 2, 3],
             "minimum": int(parts[1])},
            {"name": "axis", "directions": [0, 1], "minimum": int(parts[3])},
        ]
    raise ValueError("unexpected frontier case name")


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def independent_counts(problem, targets):
    cells = [tuple(point) for point in problem["cells"]]
    labels = {point: index for index, point in enumerate(cells)}
    xs, ys = zip(*cells, strict=True)
    counts = [0, 0, 0, 0]
    protected = []
    for x in range(min(xs) - problem["k"] + 1, max(xs) + problem["k"]):
        for y in range(min(ys) - problem["k"] + 1, max(ys) + problem["k"]):
            for direction, (dx, dy) in enumerate(DIRECTIONS):
                mask = 0
                for offset in range(problem["k"]):
                    label = labels.get((x + offset * dx, y + offset * dy))
                    if label is not None:
                        mask |= 1 << label
                if mask.bit_count() >= 2 and any(target & mask == target for target in targets):
                    counts[direction] += 1
                    protected.append([x, y, direction])
    return {"total": sum(counts), "by_direction": counts,
            "protected_real_lines": protected}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    args.output.mkdir(parents=True)
    base = ROOT / "certificates/defense-twelve-cell-frontier-v1"
    source_audits = []
    results = {}
    files = {}
    for deployment_name, run_name in DEPLOYMENTS:
        deployment = base / deployment_name
        source = deployment / "source"
        manifest_path = source / "source-manifest.json"
        manifest = json.loads(manifest_path.read_text())
        if any(digest(source / name) != expected for name, expected in manifest.items()):
            raise ValueError("a frozen deployment source changed")
        files[str(manifest_path.relative_to(ROOT))] = digest(manifest_path)
        source_audits.append({"deployment": deployment_name, "files": len(manifest),
                              "manifest_sha256": digest(manifest_path)})
        prepared_path = source / "prepared" / "manifest.json"
        prepared, prepared_sha = read_record(prepared_path)
        if (prepared.get("schema") not in {
                "connectplay-twelve-cell-frontier-prepared-v1",
                "connectplay-constrained-capacity-manifest-v1",
            } or prepared.get("cells") != CELLS or prepared.get("k") != 7):
            raise ValueError("frozen prepared manifest changed its geometry")
        prepared_cases = {row["name"]: row for row in prepared["cases"]}
        if len(prepared_cases) != len(prepared["cases"]):
            raise ValueError("duplicate prepared case")
        files[str(prepared_path.relative_to(ROOT))] = prepared_sha
        run = deployment / run_name
        batch = json.loads((run / "batch-summary.json").read_text())
        if (batch["all_exit_zero"] is not True or batch["all_children_reaped"] is not True
                or batch["source_unchanged"] is not True):
            raise ValueError("remote batch lifecycle did not close cleanly")
        if {row["case"] for row in batch["results"]} != prepared_cases.keys():
            raise ValueError("remote lifecycle cases differ from the frozen prepared manifest")
        for lifecycle in batch["results"]:
            name = lifecycle["case"]
            if name in results or lifecycle["hard_timeout"] or lifecycle["exit_code"]:
                raise ValueError("duplicate, timed-out or failed frontier case")
            case = run / name
            summary_path = case / "summary.json"
            if digest(summary_path) != lifecycle["summary_sha256"]:
                raise ValueError("lifecycle and case summary differ")
            summary = json.loads(summary_path.read_text())
            result, result_sha = read_record(case / "result.json.gz", summary["result_sha256"])
            prepared_row = prepared_cases[name]
            problem_path = source / "prepared" / prepared_row["problem"]
            problem, problem_file_sha = read_record(
                problem_path, prepared_row["file_sha256"]
            )
            if (problem_file_sha != prepared_row["file_sha256"]
                    or problem != result["problem"]
                    or problem["problem_sha256"] != prepared_row["problem_sha256"]
                    or problem["cells"] != CELLS or problem["size"] != 12
                    or problem["k"] != 7
                    or problem["constraints"] != expected_constraints(name)
                    or summary["problem_sha256"] != problem["problem_sha256"]
                    or summary["constraints"] != problem["constraints"]):
                raise ValueError("result is not the exact frozen named frontier problem")
            files[str(problem_path.relative_to(ROOT))] = problem_file_sha
            stored, stored_sha = read_record(
                case / "verification.json", summary["verification_sha256"]
            )
            review = verify_constrained_result(result, solver_seconds=90)
            if (result_sha != summary["result_sha256"]
                    or stored_sha != summary["verification_sha256"]
                    or stored["verified"] is not True or stored["status"] != review["status"]
                    or stored["attack_states"] != review["attack_states"]
                    or stored["defense_states"] != review["defense_states"]):
                raise ValueError("stored and cold constrained-capacity replays differ")
            actual = None
            if result["best_certificate"] is not None:
                actual = independent_counts(
                    result["problem"], result["best_certificate"]["targets"]
                )
                report = result["best_report"]
                if (actual["total"] != report["total"]
                        or actual["by_direction"] != report["by_direction"]):
                    raise ValueError("independent coordinate capacity differs")
            results[name] = {"status": result["status"], "constraints": summary["constraints"],
                             "result_sha256": result_sha, "verification_sha256": stored_sha,
                             "cold_replay": review, "independent_positive_capacity": actual,
                             "rounds": result["rounds"],
                             "attack_records": len(result["attack_pool"])}
            for path in (summary_path, case / "result.json.gz", case / "verification.json"):
                files[str(path.relative_to(ROOT))] = digest(path)

    expected_infeasible = {
        "total-49", "axis-37", "total-48-axis-24", "total-47-axis-24",
        "total-46-axis-26", "total-45-axis-27", "total-44-axis-28",
        "total-45-axis-26", "total-44-axis-27", "total-43-axis-30",
        "total-43-axis-32", "total-42-axis-33", "total-41-axis-34",
        "total-40-axis-35",
    }
    expected_safe = {"total-46-axis-25", "total-43-axis-28", "total-42-axis-30",
                     "total-40-axis-32", "total-36-axis-36"}
    if (expected_infeasible | expected_safe != results.keys()
            or any(results[name]["status"] != "constraints_infeasible"
                   for name in expected_infeasible)
            or any(results[name]["status"] != "safe" for name in expected_safe)):
        raise ValueError("frontier statuses do not prove the declared integer cases")

    density = Fraction(119, 120)
    proof = {
        "notation": {"T": "one tile's total protected real-line capacity",
                     "A": "the same tile's horizontal-plus-vertical capacity",
                     "D": "48-T, an integer capacity deficit"},
        "verified_facts": [
            "T <= 48",
            "A <= 36",
            "T >= 47 implies A <= 23",
            "T >= 45 implies A <= 25",
            "T >= 44 implies A <= 26",
            "T >= 43 implies A <= 29",
            "T >= 42 implies A <= 32",
            "T >= 41 implies A <= 33",
            "T >= 40 implies A <= 34",
        ],
        "integer_case_consequence": "A <= 23 + 3*D/2 for every safe tile",
        "periodic_sum": [
            "For K tiles and total deficit E=sum(D), union C <= 48*K-E.",
            "There are 24*K diagonal line classes, so C <= sum(A)+24*K "
            "<= 47*K+3*E/2.",
            "Three times the first inequality plus twice the second gives 5*C <= 238*K.",
        ],
        "density_upper_bound": [density.numerator, density.denominator],
        "nonperiodic_extension": "The tile diameter is bounded; applying the finite inequality "
                                 "to expanding boxes changes counts only by O(boundary), giving "
                                 "the same upper-density bound.",
        "scope": "D4 images of this exact twelve-cell staircase, tiled disjointly, with an "
                 "arbitrary independently safe local strategy per tile. Cross-tile responses, "
                 "other shapes and the full G7 game are not excluded.",
    }
    audit = {"schema": "connectplay-twelve-cell-frontier-independent-audit-v1",
             "verified": True, "source_audits": source_audits, "cases": results,
             "derived_bound": proof, "input_files": files,
             "current_auditor_sha256": digest(Path(__file__))}
    audit_sha = write_record(args.output / "audit.json", audit)
    print(json.dumps({"verified": True, "cases": len(results),
                      "density_upper_bound": [119, 120], "audit_sha256": audit_sha}), flush=True)


if __name__ == "__main__":
    main()
