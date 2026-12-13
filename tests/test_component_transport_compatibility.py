"""Existing full-board components implement a label transport without new proof code."""

from copy import deepcopy
from itertools import permutations

import pytest

from connectplay.block_grouped import verify_defense
from connectplay.block_search import LocalGame, replay_local
from connectplay.label_transport import map_targets


def source_proof(size, targets):
    game = LocalGame(size, targets)
    rows = game.certificate(True)
    return {"targets": targets, "defense": rows,
            "checked_states": replay_local(size, targets, rows, True)}


def component_transport(size, source, mapping):
    return {"targets": list(map_targets(size, source["targets"], mapping)),
            "components": [{"cells": list(mapping), "certificate": source}],
            "checked_states": source["checked_states"]}


def test_every_four_cell_nonunary_target_family_as_existing_component():
    candidates = [mask for mask in range(1, 16) if mask.bit_count() >= 2]
    for family in range(1 << len(candidates)):
        targets = [mask for index, mask in enumerate(candidates) if family >> index & 1]
        if not LocalGame(4, targets).safe():
            continue
        source = source_proof(4, targets)
        for mapping in ((1, 2, 3, 0), (3, 2, 1, 0), (1, 0, 2, 3)):
            moved = component_transport(4, source, mapping)
            assert verify_defense(4, moved) == source["checked_states"]
            assert LocalGame(4, moved["targets"]).safe()


def test_adaptive_eight_cell_source_with_actual_neutral_labels():
    source = source_proof(8, [14, 19, 35, 42, 51, 52])
    for prefix in permutations((0, 1, 6, 7)):
        mapping = [*prefix[:2], 2, 3, 4, 5, *prefix[2:]]
        moved = component_transport(8, source, mapping)
        assert verify_defense(8, moved) == source["checked_states"]
        assert LocalGame(8, moved["targets"]).safe()


@pytest.mark.parametrize("mutation", ["overlap", "unprotected_target", "wrong_count"])
def test_malformed_full_board_component_is_rejected(mutation):
    moved = deepcopy(component_transport(4, source_proof(4, [3, 12]), [2, 0, 3, 1]))
    if mutation == "overlap":
        moved["components"][0]["cells"][0] = moved["components"][0]["cells"][1]
    elif mutation == "unprotected_target":
        moved["targets"] = [1]
    else:
        moved["checked_states"] += 1
    with pytest.raises(ValueError):
        verify_defense(4, moved)
