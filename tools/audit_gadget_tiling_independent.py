"""Read-only positive-construction audit for the final periodic gadget proposals."""

import argparse
import gzip
import hashlib
import importlib.util
import json
import sys
from copy import deepcopy
from pathlib import Path

from connectplay.block_grouped import verify_defense

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "tools"))


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def literal_lines(cells, targets, k):
    positions = {tuple(point): i for i, point in enumerate(cells)}
    result = set()
    for d, (dx, dy) in enumerate(((1, 0), (0, 1), (1, 1), (1, -1))):
        for x in range(min(p[0] for p in cells) - k, max(p[0] for p in cells) + k + 1):
            for y in range(min(p[1] for p in cells) - k, max(p[1] for p in cells) + k + 1):
                labels = set()
                for step in range(k):
                    label = positions.get((x + dx * step, y + dy * step))
                    if label is not None:
                        labels.add(label)
                if any({i for i in range(len(cells)) if t >> i & 1} <= labels for t in targets):
                    result.add((x, y, d))
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    source_path = ROOT / "tools/search_gadget_tiling.py"
    source_raw = source_path.read_bytes()
    spec = importlib.util.spec_from_file_location("reviewed_gadget", source_path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    core_raw = module.CORE.read_bytes()
    if sha(core_raw) != module.CORE_SHA:
        raise ValueError("reviewed complete source certificate changed")
    core = json.loads(gzip.decompress(core_raw))
    states = verify_defense(12, core)
    if states != 652:
        raise ValueError("full twelve-cell safety proof differs")
    _, orientations = module.candidates(module.CELLS, core["targets"], 12, 12, 7, [0, 1, 2, 3])
    counts = []
    for row, transform in zip(orientations, module.TRANSFORMS, strict=True):
        a, b, c, d = transform
        determinant = a * d - b * c
        if determinant not in (-1, 1):
            raise ValueError("D4 map is not a lattice label bijection")
        raw = [(a * x + b * y, c * x + d * y) for x, y in module.CELLS]
        xmin, ymin = min(x for x, _ in raw), min(y for _, y in raw)
        if row["cells"] != [(x - xmin, y - ymin) for x, y in raw]:
            raise ValueError("D4 orientation changed the point label order")
        restored = [((d * (x + xmin) - b * (y + ymin)) // determinant,
                     (-c * (x + xmin) + a * (y + ymin)) // determinant)
                    for x, y in row["cells"]]
        if restored != module.CELLS:
            raise ValueError("D4 inverse does not recover every original proof label")
        actual = literal_lines(row["cells"], core["targets"], 7)
        if actual != set(map(tuple, row["actual_lines"])) or len(actual) != 48:
            raise ValueError("third literal actual line count or set differs")
        counts.append(len(actual))
    # Explicit valid periodic construction for an even four-cell/two-pair toy gadget.
    options, _ = module.candidates([(i, 0) for i in range(4)], [3, 12], 8, 2, 3, [0])
    selected = [next(i for i, option in enumerate(options)
                     if option["orientation"] == 0 and option["translation"] == [x, y])
                for y in range(2) for x in (0, 4)]
    witnesses = module.verify_selection(options, selected, [3, 12], 8, 2, 3, [0])
    if len(witnesses) != 16:
        raise ValueError("positive toy omitted an actual line class")
    moved = deepcopy(options)
    for ordinal, index in enumerate(selected):
        moved[index]["cells"] = [(x + 8 * (ordinal - 2), y - 6)
                                  for x, y in moved[index]["cells"]]
    shifted = module.verify_selection(moved, selected, [3, 12], 8, 2, 3, [0])
    if len(shifted) != 16:
        raise ValueError("negative-coordinate period lifts changed the true tiling")
    failures = []
    variants = []
    single_lift = deepcopy(options)
    x, y = single_lift[selected[0]]["cells"][1]
    single_lift[selected[0]]["cells"][1] = (x + 8, y)
    variants.append(("same_residue_but_wrong_actual_tile_copy", single_lift, selected))
    swapped_labels = deepcopy(options)
    points = swapped_labels[selected[0]]["cells"]
    points[1], points[2] = points[2], points[1]
    variants.append(("same_cells_wrong_target_labels", swapped_labels, selected))
    variants.append(("overlapping_selected_tile", options, [*selected, selected[0]]))
    variants.append(("missing_actual_cells", options, selected[:-1]))
    for name, candidate_options, candidate_selection in variants:
        try:
            module.verify_selection(candidate_options, candidate_selection, [3, 12], 8, 2, 3, [0])
        except ValueError:
            failures.append(name)
        else:
            raise ValueError("tampered positive construction was accepted: " + name)
    if source_path.read_bytes() != source_raw or module.CORE.read_bytes() != core_raw:
        raise ValueError("source changed during independent read-only audit")
    report = {"verified": True, "source_sha256": sha(source_raw), "core_sha256": sha(core_raw),
        "fresh_complete_core_proof_states": states, "D4_label_inverse_checks": 8,
        "third_literal_protected_line_counts": counts,
        "small_positive_line_witnesses": len(witnesses),
        "whole_tile_negative_period_shift_preserves_construction": True,
        "negative_controls_rejected": failures,
        "mathematical_review": [
            "D4 transforms preserve original proof label order; normalization is one translation.",
            "Exact ownership of each residue gives a disjoint partition of the infinite board "
            "by periodic tile copies.",
            "The owner key includes candidate identity and both actual period-copy offsets; "
            "equal residue does not merge different tiles.",
            "Every seven-line start and direction in one period is checked using actual lifted "
            "points; translation proves all starts.",
            "An even safe twelve-cell local strategy in every actual tile responds within the "
            "attacked tile.",
            "Candidate-mask deduplication retains an actual representative with identical Boolean "
            "incidence; final lifted verification validates positives."],
        "artifact_requirement": "A reusable positive must bind the exact input/options, selected "
                                "indices and original full core proof; verify_selection alone "
                                "assumes those supplied candidate cells and targets came from "
                                "the checked source.",
        "solver_unsat_or_unknown_is_independently_proved_exclusion": False,
        "frozen_root_source_modified": False,
        "audit_source_sha256": sha(Path(__file__).read_bytes())}
    (args.output / "reviewed-source.py").write_bytes(source_raw)
    (args.output / "audit-source.py").write_bytes(Path(__file__).read_bytes())
    with (args.output / "audit.json").open("x") as f:
        json.dump(report, f, indent=2)
        f.write("\n")
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
