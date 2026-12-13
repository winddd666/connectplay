import gzip
import json
import os
import random
import subprocess
from copy import deepcopy
from itertools import permutations
from pathlib import Path

import pytest

from connectplay.label_transport import map_targets
from connectplay.swap_transport import (
    independent_score,
    native_input,
    sha,
    source_identity,
    verify_proposal,
    verify_question,
)

ROOT = Path(__file__).resolve().parents[1]
BINARY = Path(
    os.environ.get(
        "CONNECTPLAY_SWAP_NATIVE",
        ROOT / "certificates/defense-arbitrary-label-v1/control-v1/price-label-swaps",
    )
)
PREPARED = ROOT / "certificates/defense-arbitrary-label-v1/prepared-g1-v1"


def native_scores(size, targets, lines, mappings):
    result = subprocess.run(
        [str(BINARY), "--score-batch"],
        input=native_input(size, targets, lines, mappings),
        capture_output=True,
        timeout=5,
        check=True,
    )
    values = [json.loads(line) for line in result.stdout.splitlines()]
    assert len(values) == len(mappings)
    return values


def slow(size, targets, lines, mapping):
    moved = [{mapping[i] for i in range(size) if target >> i & 1} for target in targets]
    hit = [
        row
        for row in lines
        if any(t <= {i for i in range(size) if row["mask"] >> i & 1} for t in moved)
    ]
    return sum(row["weight"] for row in hit), len(hit)


def test_all_four_cell_target_families_and_all_label_bijections():
    masks = [mask for mask in range(1, 16) if mask.bit_count() >= 2]
    # Different real lines may have equal masks; each remains one OR term.
    lines = [{"mask": mask, "weight": i + 1} for i, mask in enumerate([*masks, 3, 15])]
    mappings = list(permutations(range(4)))
    for family in range(1, 1 << len(masks)):
        targets = [mask for i, mask in enumerate(masks) if family >> i & 1]
        for mapping, actual in zip(
            mappings, native_scores(4, targets, lines, mappings), strict=True
        ):
            assert (actual["score"], actual["raw"]) == slow(4, targets, lines, mapping)


def test_random_six_eight_and_24_high_label_permutations_and_swaps():
    rng = random.Random(660924)
    for size in (6, 8, 24):
        for _ in range(16):
            targets = [
                sum(1 << i for i in rng.sample(range(size), rng.randint(2, min(5, size))))
                for _ in range(10)
            ]
            targets.append((1 << (size - 1)) | 1)
            lines = [
                {
                    "mask": sum(
                        1 << i for i in rng.sample(range(size), rng.randint(2, min(7, size)))
                    ),
                    "weight": rng.randrange(100000),
                }
                for _ in range(32)
            ]
            lines.append({"mask": (1 << (size - 1)) | 1, "weight": 123456})
            mappings = []
            for _ in range(16):
                p = list(range(size))
                rng.shuffle(p)
                mappings.append(p.copy())
                a, b = rng.sample(range(size), 2)
                p[a], p[b] = p[b], p[a]
                mappings.append(p)
            for p, actual in zip(
                mappings, native_scores(size, targets, lines, mappings), strict=True
            ):
                assert (actual["score"], actual["raw"]) == slow(size, targets, lines, p)


def test_native_positive_single_swap_and_budget_unknown(tmp_path):
    for name, weight in (("positive", 1), ("unknown", 0)):
        path = tmp_path / (name + ".txt")
        path.write_bytes(native_input(4, [3], [{"mask": 6, "weight": weight}], [list(range(4))]))
        result = subprocess.run(
            [str(BINARY), "--search", str(path), "0.1", "10000", "7733", "1"],
            capture_output=True,
            text=True,
            timeout=5,
            check=True,
        )
        final = json.loads(result.stdout.splitlines()[-1])
        assert final["evaluations"] <= 10000
        assert final["score"] == weight
        assert final["event"] == ("threshold_proposal" if weight else "budget_exhausted")


def actual_source():
    matrix = json.loads((PREPARED / "matrix.json").read_bytes())
    row = matrix["sources"][0]
    raw = [
        (PREPARED / row[role]["path"]).read_bytes() for role in ("release", "pool", "verification")
    ]
    return matrix, row, raw, source_identity(*raw, row["expected"])


def test_real_source_full_report_identity_and_candidate_bijection_bbox():
    matrix, row, raw, source = actual_source()
    case = matrix["cases"][0]
    question = json.loads((PREPARED / case["question"]["path"]).read_bytes())
    bound = (PREPARED / matrix["bound"]["path"]).read_bytes()
    verify_question(question, bound, source["source_targets"])
    rng = random.Random(87044)
    for _ in range(16):
        p = list(range(24))
        rng.shuffle(p)
        target = map_targets(24, source["source_targets"], p)
        score = independent_score(question, target)
        proposal = {"permutation": p, "score": score["score"], "raw": score["raw"]}
        report = verify_proposal(question, proposal, source)
        assert report["verified"] and not report["full_game_replayed_here"]
        assert report["source"]["source_proof_states_previously_replayed"] == 123630
        bad = deepcopy(proposal)
        bad["permutation"][0] = bad["permutation"][1]
        with pytest.raises(ValueError, match="bijection"):
            verify_proposal(question, bad, source)
        bad = deepcopy(proposal)
        bad["score"] += 1
        with pytest.raises(ValueError, match="score"):
            verify_proposal(question, bad, source)
    bad_question = deepcopy(question)
    bad_question["threshold"] -= 1
    with pytest.raises(ValueError, match="question"):
        verify_question(bad_question, bound, source["source_targets"])
    bad_source = deepcopy(source)
    bad_source["source_targets"].pop()
    with pytest.raises(ValueError, match="target family"):
        verify_proposal(question, proposal, bad_source)
    for i in range(3):
        altered = raw.copy()
        altered[i] += b" "
        with pytest.raises(ValueError, match="source bytes"):
            source_identity(*altered, row["expected"])
    altered = json.loads(raw[2])
    altered["defense_states"] -= 1
    altered_raw = json.dumps(altered).encode()
    expected = {**row["expected"], "verification_sha256": sha(altered_raw)}
    with pytest.raises(ValueError, match="complete replay"):
        source_identity(raw[0], raw[1], altered_raw, expected)
    pool = json.loads(gzip.decompress(raw[1]))
    pool["certificates"][0]["targets"].pop()
    pool_raw = gzip.compress(json.dumps(pool).encode())
    expected = {**row["expected"], "pool_sha256": sha(pool_raw)}
    with pytest.raises(ValueError, match="complete replay"):
        source_identity(raw[0], pool_raw, raw[2], expected)
