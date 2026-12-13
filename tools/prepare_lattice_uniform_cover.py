"""Freeze all index-12 uniform-cover questions from a screened core census."""

import argparse
import json
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import LatticeTiling, make_lattice_cover_problem
from connectplay.lattice_shape_scope import lattice_shape_classes

ROOT = Path(__file__).resolve().parents[1]
POSITIVE2302 = (
    ROOT / "certificates/defense-lattice-positive2302-cover-v1/prepared-v1/"
    "period-1x1.json.gz"
)
POSITIVE2302_SHA = "e9037df207dfaaf2cf1c22e70388e4abd90100a72357f0383cda485ada620183"


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--census", type=Path, required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("a new output directory is required")
    census, census_sha = read_record(args.census)
    shapes, growth_counts = lattice_shape_classes()
    shape_index = {row["class_index"]: row for row in shapes}
    rows = census["rows"]
    if (census.get("schema") != "connectplay-lattice-uniform-cover-census-v1"
            or census.get("shape_classes") != 2_712
            or census.get("lattice_witnesses") != 3_228
            or census.get("witness_counts") != {
                "geometric_singletons": 1_683, "seed_sat": 1, "seed_unsat": 1_544,
            }
            or len(rows) != 3_228
            or census.get("growth_counts") != list(growth_counts)):
        raise ValueError("uniform-cover census identity differs")
    args.output.mkdir(parents=True)
    cases = []
    status_counts = {}
    for index, row in enumerate(rows):
        shape = shape_index[row["shape_class"]]
        cells = tuple(map(tuple, shape["cells"]))
        lattice = tuple(row["lattice"])
        declared_lattices = {
            (item["a"], item["b"], item["c"]) for item in shape["lattices"]
        }
        if lattice not in declared_lattices:
            raise ValueError("census lattice is not a declared shape witness")
        name = (f"uniform-{row['shape_class']:04d}-"
                f"hnf-{lattice[0]}-{lattice[1]}-{lattice[2]}")
        if row["status"] == "seed_sat":
            if row["shape_class"] != 2302 or lattice != (6, 3, 2):
                raise ValueError("unexpected surviving uniform-cover seed model")
            problem, problem_file_sha = read_record(POSITIVE2302, POSITIVE2302_SHA)
            source_kind = "expanded-positive2302"
        else:
            tiling = LatticeTiling(cells, lattice, (1, 1))
            lines = tiling.intersection_classes(7)
            if (len(set(lines)) != row["line_classes"]
                    or len({item for line in lines for item in line})
                    != row["target_variables"]):
                raise ValueError("census geometry counts differ")
            result_path = ROOT / row["capacity_result"]
            capacity, result_sha = read_record(
                result_path, row["capacity_result_sha256"]
            )
            if tuple(map(tuple, capacity["problem"]["cells"])) != cells:
                raise ValueError("capacity result cells differ")
            attacks = {
                tuple(sorted(attack["targets"])): attack
                for attack in capacity["attack_pool"]
            }
            if row["status"] == "geometric_singletons":
                if not any(not line for line in lines):
                    raise ValueError("geometric singleton obstruction disappeared")
                selected = []
            elif row["status"] == "seed_unsat":
                selected = []
                for targets in row["unsat_core_attack_targets"]:
                    key = tuple(targets)
                    if key not in attacks:
                        raise ValueError("census attack core is absent from source result")
                    selected.append({
                        "kind": 0,
                        "kinds": [0],
                        **attacks[key],
                        "source_result_sha256": result_sha,
                    })
            else:
                raise ValueError("invalid census outcome")
            problem = make_lattice_cover_problem(
                tiling, 7, selected,
                source={
                    "purpose": "uniform full-cover exclusion",
                    "shape_class": row["shape_class"],
                    "lattice": list(lattice),
                    "census_sha256": census_sha,
                    "capacity_results": {
                        str(result_path.relative_to(ROOT)): result_sha,
                    },
                },
            )
            source_kind = row["status"]
            problem_file_sha = None
        problem_path = args.output / f"{name}.json.gz"
        written_sha = write_record(problem_path, problem)
        if problem_file_sha is not None and written_sha != problem_file_sha:
            raise ValueError("copied positive2302 problem bytes differ")
        cases.append({
            "name": name,
            "problem": problem_path.name,
            "file_sha256": written_sha,
            "problem_sha256": problem["problem_sha256"],
            "period": [1, 1],
            "line_classes": problem["line_classes"],
            "target_variables": problem["target_variables"],
            "seed_cores": len(problem["seed_cores"]),
            "shape_class": row["shape_class"],
            "lattice": list(lattice),
            "source_kind": source_kind,
        })
        status_counts[source_kind] = status_counts.get(source_kind, 0) + 1
        if (index + 1) % 250 == 0:
            print(json.dumps({"prepared": index + 1}), flush=True)
    manifest = {
        "schema": "connectplay-lattice-cover-manifest-v1",
        "scope": "all-index12-uniform-covers",
        "shape_classes": len(shapes),
        "lattice_witnesses": len(cases),
        "census": str(args.census.resolve().relative_to(ROOT)),
        "census_sha256": census_sha,
        "source_counts": status_counts,
        "cases": cases,
    }
    manifest_sha = write_record(args.output / "manifest.json", manifest)
    print(json.dumps({"cases": len(cases), "source_counts": status_counts,
                      "manifest_sha256": manifest_sha}), flush=True)


if __name__ == "__main__":
    main()
