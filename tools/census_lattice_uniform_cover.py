"""Screen every index-12 lattice tiling for a uniform local full cover."""

import argparse
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import z3

from connectplay.immutable_records import read_record, write_record
from connectplay.lattice_cover import LatticeTiling
from connectplay.lattice_shape_scope import lattice_shape_classes

ROOT = Path(__file__).resolve().parents[1]
ROW_SOURCE = ROOT / "certificates/defense-twelve-shape-capacity-v1/deployment-v1/source"
ROW_RUN = ROOT / "certificates/defense-twelve-shape-capacity-v1/deployment-v1/remote-run-v1"
BROAD_SOURCE = ROOT / "certificates/defense-lattice-twelve-capacity-v1/deployment-v1/source"
BROAD_RUN = ROOT / "certificates/defense-lattice-twelve-capacity-v1/deployment-v1/remote-run-v1"
RETRY_SOURCE = ROOT / "certificates/defense-lattice-twelve-capacity-v1/deployment-retry-v1/source"
RETRY_RUN = (
    ROOT / "certificates/defense-lattice-twelve-capacity-v1/"
    "deployment-retry-v1/remote-run-v1"
)
AUDITS = (
    ROOT / "certificates/defense-twelve-shape-capacity-v1/independent-audit-v1/audit.json",
    ROOT / "certificates/defense-lattice-twelve-capacity-v1/independent-audit-v1/audit.json",
    ROOT / "certificates/defense-lattice-twelve-capacity-v1/independent-retry-audit-v1/audit.json",
)


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def screen_shape(task):
    shape, result_path_text, result_sha = task
    result_path = Path(result_path_text)
    result, actual_sha = read_record(result_path, result_sha)
    cells = tuple(map(tuple, shape["cells"]))
    if tuple(map(tuple, result["problem"]["cells"])) != cells:
        raise ValueError("capacity result belongs to another lattice shape")
    attacks = sorted({tuple(sorted(record["targets"]))
                      for record in result["attack_pool"]},
                     key=lambda row: (len(row), row))
    rows = []
    for witness in shape["lattices"]:
        lattice = witness["a"], witness["b"], witness["c"]
        tiling = LatticeTiling(cells, lattice, (1, 1))
        lines = sorted(set(tiling.intersection_classes(7)))
        pool = sorted({item for line in lines for item in line})
        if any(not line for line in lines):
            rows.append({
                "shape_class": shape["class_index"],
                "lattice": list(lattice),
                "status": "geometric_singletons",
                "line_classes": len(lines),
                "target_variables": len(pool),
                "source_attack_records": len(attacks),
                "applicable_attacks": 0,
                "unsat_core_clauses": 1,
                "unsat_core_attack_targets": [],
                "seed_model_targets": None,
                "capacity_result": str(result_path.relative_to(ROOT)),
                "capacity_result_sha256": actual_sha,
            })
            continue
        variables = {item: z3.Bool(f"x_{index}")
                     for index, item in enumerate(pool)}
        solver = z3.Solver()
        solver.set(unsat_core=True, random_seed=0)
        for index, line in enumerate(lines):
            solver.assert_and_track(
                z3.Or([variables[item] for item in line]), f"L{index}"
            )
        applicable = [targets for targets in attacks
                      if all((0, target) in variables for target in targets)]
        for index, targets in enumerate(applicable):
            solver.assert_and_track(
                z3.Or([z3.Not(variables[0, target]) for target in targets]),
                f"A{index}",
            )
        verdict = solver.check()
        if verdict == z3.unsat:
            labels = [str(label) for label in solver.unsat_core()]
            attack_indices = sorted(
                int(label[1:]) for label in labels if label.startswith("A")
            )
            status = "seed_unsat"
            core_targets = [list(applicable[index]) for index in attack_indices]
            model_targets = None
            core_clauses = len(labels)
        elif verdict == z3.sat:
            status = "seed_sat"
            core_targets = []
            model = solver.model()
            model_targets = [target for kind, target in pool
                             if z3.is_true(model.eval(variables[kind, target]))]
            core_clauses = 0
        else:
            raise ValueError("uniform-cover seed solver returned unknown")
        rows.append({
            "shape_class": shape["class_index"],
            "lattice": list(lattice),
            "status": status,
            "line_classes": len(lines),
            "target_variables": len(pool),
            "source_attack_records": len(attacks),
            "applicable_attacks": len(applicable),
            "unsat_core_clauses": core_clauses,
            "unsat_core_attack_targets": core_targets,
            "seed_model_targets": model_targets,
            "capacity_result": str(result_path.relative_to(ROOT)),
            "capacity_result_sha256": actual_sha,
        })
    return shape["class_index"], rows


def result_index(shapes):
    cells_to_class = {tuple(map(tuple, row["cells"])): row["class_index"]
                      for row in shapes}
    index = {}
    row_manifest = json.loads((ROW_SOURCE / "prepared/manifest.json").read_text())
    row_shapes = {row["class_index"]: row for row in row_manifest["shapes"]}
    for row in row_manifest["cases"]:
        cells = tuple(map(tuple, row_shapes[row["shape_class"]]["cells"]))
        shape_class = cells_to_class[cells]
        summary = json.loads((ROW_RUN / row["name"] / "summary.json").read_text())
        index[shape_class] = (
            ROW_RUN / row["name"] / "result.json.gz", summary["result_sha256"]
        )
    broad_manifest = json.loads((BROAD_SOURCE / "prepared/manifest.json").read_text())
    retry_manifest = json.loads((RETRY_SOURCE / "prepared/manifest.json").read_text())
    retries = {row["shape_class"]: row for row in retry_manifest["cases"]}
    for row in broad_manifest["cases"]:
        shape_class = row["shape_class"]
        if shape_class in retries:
            retry = retries[shape_class]
            path = RETRY_RUN / retry["name"] / "result.json.gz"
            summary_path = RETRY_RUN / retry["name"] / "summary.json"
        else:
            path = BROAD_RUN / row["name"] / "result.json.gz"
            summary_path = BROAD_RUN / row["name"] / "summary.json"
        summary = json.loads(summary_path.read_text())
        index[shape_class] = path, summary["result_sha256"]
    if set(index) != set(range(len(shapes))):
        raise ValueError("capacity result index does not cover every lattice shape")
    return index


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--workers", type=int, default=8)
    args = parser.parse_args()
    if args.output.exists() or not 1 <= args.workers <= 16:
        parser.error("a new output and one to sixteen workers required")
    audit_hashes = {}
    for path in AUDITS:
        audit, sha = read_record(path)
        if audit.get("verified") is not True:
            raise ValueError("a capacity source audit is not verified")
        audit_hashes[str(path.relative_to(ROOT))] = sha
    shapes, growth_counts = lattice_shape_classes()
    index = result_index(shapes)
    tasks = [(shape, str(index[shape["class_index"]][0]),
              index[shape["class_index"]][1]) for shape in shapes]
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as executor:
        for shape_class, rows in executor.map(screen_shape, tasks, chunksize=1):
            results.extend(rows)
            if (shape_class + 1) % 250 == 0:
                print(json.dumps({"completed_shape_classes": shape_class + 1}), flush=True)
    results.sort(key=lambda row: (row["shape_class"], row["lattice"]))
    witness_counts = Counter(row["status"] for row in results)
    by_shape = {}
    for row in results:
        by_shape.setdefault(row["shape_class"], []).append(row["status"])
    shape_counts = Counter(
        "has_seed_sat" if "seed_sat" in statuses else "all_seed_excluded"
        for statuses in by_shape.values()
    )
    report = {
        "schema": "connectplay-lattice-uniform-cover-census-v1",
        "shape_classes": len(shapes),
        "lattice_witnesses": len(results),
        "growth_counts": growth_counts,
        "witness_counts": dict(sorted(witness_counts.items())),
        "shape_counts": dict(sorted(shape_counts.items())),
        "source_audits": audit_hashes,
        "rows": results,
        "current_census_sha256": digest(Path(__file__)),
        "boundary": "Seed SAT means only that accumulated attacks do not yet exclude a "
                    "uniform cover; each such model still needs an exact local-game query.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    report_sha = write_record(args.output, report)
    print(json.dumps({"shape_classes": len(shapes), "witnesses": len(results),
                      "witness_counts": dict(witness_counts),
                      "shape_counts": dict(shape_counts),
                      "report_sha256": report_sha}), flush=True)


if __name__ == "__main__":
    main()
