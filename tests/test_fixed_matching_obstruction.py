import copy
import gzip
import json
import random
from pathlib import Path

import pytest

from connectplay.block_grouped import verify_defense
from connectplay.fixed_matching_obstruction import (
    MatchingLimit,
    find_matching,
    first_reply_matching,
    minimal_obstruction,
    verify_first_reply_matching,
    verify_matching,
    verify_obstruction,
)


def all_pairings(cells):
    if not cells:
        yield []
        return
    first = cells[0]
    for second in cells[1:]:
        for rest in all_pairings([c for c in cells if c not in (first, second)]):
            yield [[first, second], *rest]


def test_all_four_cell_target_families_against_all_perfect_matchings():
    perfect = list(all_pairings(list(range(4))))
    coverable = []
    for matching in perfect:
        pair_masks = [sum(1 << v for v in pair) for pair in matching]
        coverable.append(
            sum(1 << (t - 1) for t in range(1, 16) if any(p & t == p for p in pair_masks))
        )
    for selection in range(1 << 15):
        targets = [t for t in range(1, 16) if selection >> (t - 1) & 1]
        expected = any(selection & ~mask == 0 for mask in coverable)
        result = find_matching(4, targets)
        assert (result["status"] == "sat") == expected
        if expected:
            assert verify_matching(4, targets, result["matching"])
        else:
            assert verify_obstruction(4, targets, result["certificate"]) > 0


def test_random_six_eight_cell_families_and_inclusion_minimality():
    rng = random.Random(6541)
    for size in (6, 8):
        perfect = list(all_pairings(list(range(size))))
        for _ in range(32):
            targets = rng.sample(range(1, 1 << size), rng.randrange(1, 12))
            expected = any(
                all(any(all(t >> v & 1 for v in pair) for pair in matching) for t in targets)
                for matching in perfect
            )
            result = find_matching(size, targets)
            assert (result["status"] == "sat") == expected
            if not expected:
                core = minimal_obstruction(size, targets)
                assert core["inclusion_minimal"]
                for row in core["one_target_deletion_matchings"]:
                    assert verify_matching(
                        size,
                        [t for t in core["targets"] if t != row["removed_target"]],
                        row["matching"],
                    )


def test_pair_branch_omission_state_identity_and_extra_nodes_rejected():
    targets = [3, 5]
    proof = find_matching(4, targets)["certificate"]
    assert verify_obstruction(4, targets, proof)
    for change in ("omit", "extra", "used", "target", "selected", "size"):
        bad = copy.deepcopy(proof)
        if change == "omit":
            bad["nodes"][bad["root"]]["branches"].pop()
        elif change == "extra":
            bad["nodes"].append(copy.deepcopy(bad["nodes"][0]))
        elif change == "used":
            bad["nodes"][bad["root"]]["used"] = 1
        elif change == "target":
            bad["targets"] = [15]
        elif change == "selected":
            bad["nodes"][bad["root"]]["selected"] = 99
        else:
            bad["size"] = 6
        with pytest.raises(ValueError):
            verify_obstruction(4, targets, bad)
    with pytest.raises(MatchingLimit):
        find_matching(4, targets, max_states=0)


def test_first_reply_pairing_positive_negative_and_missing_maker_case():
    targets = [3, 12]
    proof = first_reply_matching(4, targets)
    assert proof["sufficient_strategy_found"]
    assert verify_first_reply_matching(4, targets, proof)
    bad = copy.deepcopy(proof)
    bad["cases"].pop()
    with pytest.raises(ValueError):
        verify_first_reply_matching(4, targets, bad)
    bad = copy.deepcopy(proof)
    bad["cases"][0]["breaker"] = bad["cases"][0]["maker"]
    with pytest.raises(ValueError):
        verify_first_reply_matching(4, targets, bad)
    assert not first_reply_matching(4, [1])["sufficient_strategy_found"]
    assert find_matching(4, (t for t in [3, 5]))["status"] == "unsat"


def test_actual_compressed_component_proofs_and_partition_tampers():
    root = Path(__file__).resolve().parents[1] / "certificates/defense-pricing-components-v1"
    for name, states in (("g0k0", 388), ("g1k1", 465), ("source-93", 1110), ("source-96", 1304)):
        cert = json.loads(gzip.decompress((root / name / "policy.json.gz").read_bytes()))[
            "certificates"
        ][0]
        assert verify_defense(24, cert) == states
        for mutation in ("partition", "count", "unprotected", "child"):
            bad = copy.deepcopy(cert)
            if mutation == "partition":
                bad["components"][0]["cells"][0] = bad["components"][1]["cells"][0]
            elif mutation == "count":
                bad["checked_states"] += 1
            elif mutation == "unprotected":
                bad["targets"] = [1]
            else:
                bad["components"][0]["certificate"]["targets"] = [1]
            with pytest.raises(ValueError):
                verify_defense(24, bad)
