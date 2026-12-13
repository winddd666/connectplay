"""Independent small perfect-matching enumeration and invalid positive controls."""

import json
import random
import subprocess
from copy import deepcopy
from itertools import combinations
from pathlib import Path

import pytest

from connectplay.block_grouped import verify_defense
from connectplay.block_search import LocalGame, replay_local
from connectplay.core_remainder import certificate, matching_count, native_input, verify_choice

NATIVE = Path(__file__).resolve().parents[1] / (
    "certificates/defense-core-remainder-v1/control-v1/native")


def all_matchings(cells):
    if not cells:
        yield []
        return
    for b in cells[1:]:
        remaining = [x for x in cells if x not in (cells[0], b)]
        for rest in all_matchings(remaining):
            yield [[cells[0], b], *rest]


@pytest.mark.parametrize("size", [4, 6, 8])
@pytest.mark.parametrize("mode", [0, 1, 2])
def test_all_matchings_against_separate_union_enumeration(size, mode):
    rng = random.Random(97504 + size * 100 + mode)
    universe = [sum(1 << i for i in cells) for n in (2, 3)
                for cells in combinations(range(size), n)]
    lines = universe if mode == 0 else [rng.choice(universe) for _ in range(80)]
    if mode == 2:
        lines += [(1 << size) - 1] * 4  # Distinct real lines may have identical intersections.
    embeddings = [[0, 1], [2, 0]]
    encoded = native_input(size, lines, 2, [3], embeddings)
    result = subprocess.run([str(NATIVE), "5"], input=encoded,
                            capture_output=True, timeout=6, check=True)
    proposals = [json.loads(line) for line in result.stdout.splitlines()]
    assert proposals[-1]["complete"]
    for index, cells in enumerate(embeddings):
        values = []
        for pairs in all_matchings([i for i in range(size) if i not in cells]):
            targets = [frozenset(cells), *map(frozenset, pairs)]
            hits = [any(target <= {i for i in range(size) if mask >> i & 1}
                        for target in targets) for mask in lines]
            values.append(sum(hits))
        proposal = proposals[index]
        assert proposal["complete"]
        assert proposal["index"] == index
        assert proposal["evaluations"] == matching_count(size - 2) == len(values)
        assert verify_choice(size, lines, [3], embeddings, proposal)["raw"] == max(values)
    assert proposals[-1]["evaluations"] == 2 * matching_count(size - 2)


def test_false_positive_rejected_and_complete_proof_replayed():
    game = LocalGame(2, [3])
    proof = game.certificate(True)
    core = {"targets": [3], "defense": proof, "checked_states": replay_local(2, [3], proof, True)}
    cert = certificate(6, core, [0, 1], [[2, 3], [4, 5]])
    assert verify_defense(6, cert) == 9
    proposal = {"index": 0, "pairs": [[2, 3], [4, 5]], "raw": 4}
    lines = [3, 12, 48, 63]
    assert verify_choice(6, lines, [3], [[0, 1]], proposal)["raw"] == 4
    variants = []
    for key, value in (("pairs", [[0, 2], [4, 5]]), ("pairs", [[2, 3], [3, 4]]),
                       ("pairs", [[2, 3]]), ("raw", 5), ("index", 1)):
        bad = deepcopy(proposal)
        bad[key] = value
        variants.append(bad)
    for bad in variants:
        with pytest.raises(ValueError):
            verify_choice(6, lines, [3], [[0, 1]], bad)
    wrong = deepcopy(cert)
    wrong["components"][0]["certificate"]["defense"] = []
    with pytest.raises(ValueError):
        verify_defense(6, wrong)
