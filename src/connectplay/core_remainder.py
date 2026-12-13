"""Exact union scoring and ordinary proofs for a safe core plus disjoint pairs."""

from copy import deepcopy
from math import prod

from connectplay.block_grouped import verify_defense
from connectplay.block_search import LocalGame, replay_local


def matching_count(size):
    if type(size) is not int or size < 0 or size % 2:
        raise ValueError("an even unused-cell count is required")
    return prod(range(1, size, 2))


def mapped_targets(size, targets, cells):
    if (len(set(cells)) != len(cells) or any(type(i) is not int or not 0 <= i < size
                                           for i in cells)):
        raise ValueError("the complete core embedding must be injective")
    if any(type(t) is not int or t <= 0 or t >> len(cells) for t in targets):
        raise ValueError("core target escapes its exact local labels")
    return sorted(sum(1 << cells[i] for i in range(len(cells)) if target >> i & 1)
                  for target in targets)


def native_input(size, lines, core_size, core_targets, embeddings):
    if (size < 2 or size > 24 or size % 2 or core_size < 0 or core_size > size
            or core_size % 2 or len(lines) > 256 or not embeddings):
        raise ValueError("bounded even core/remainder board required")
    if any(type(mask) is not int or mask <= 0 or mask >> size for mask in lines):
        raise ValueError("actual line mask is invalid")
    for cells in embeddings:
        if len(cells) != core_size:
            raise ValueError("core embedding changed its exact number of neutral cells")
        mapped_targets(size, core_targets, cells)
    rows = [f"CORE_MATCH_V1 {size} {len(lines)} {core_size} {len(core_targets)} {len(embeddings)}",
            " ".join(map(str, lines)), " ".join(map(str, core_targets))]
    rows.extend(" ".join(map(str, cells)) for cells in embeddings)
    return ("\n".join(rows) + "\n").encode()


def verify_choice(size, lines, core_targets, embeddings, proposal):
    index = proposal["index"]
    if type(index) is not int or not 0 <= index < len(embeddings):
        raise ValueError("proposal has no frozen core embedding")
    core = embeddings[index]
    targets = mapped_targets(size, core_targets, core)
    occupied = set(core)
    for pair in proposal["pairs"]:
        if (len(pair) != 2 or len(set(pair)) != 2
                or any(type(i) is not int or not 0 <= i < size for i in pair)
                or occupied.intersection(pair)):
            raise ValueError("pair overlaps the core, another pair, or an invalid label")
        occupied.update(pair)
        targets.append(sum(1 << i for i in pair))
    if occupied != set(range(size)):
        raise ValueError("remainder matching omits an actual local cell")
    targets.sort()
    covered = [i for i, mask in enumerate(lines) if any(t & mask == t for t in targets)]
    if type(proposal["raw"]) is not int or len(covered) != proposal["raw"]:
        raise ValueError("native score differs from complete actual line union")
    return {"verified": True, "embedding_index": index, "core_cells": list(core),
            "pairs": proposal["pairs"], "targets": targets,
            "raw": len(covered), "covered_line_indices": covered,
            "source_core_safe_verified_here": False}


def certificate(size, core_certificate, core_cells, pairs):
    core = deepcopy(core_certificate)
    count = verify_defense(len(core_cells), core)
    child_game = LocalGame(2, [3])
    child_defense = child_game.certificate(True)
    pair_count = replay_local(2, [3], child_defense, True)
    pair_certificate = {"targets": [3], "defense": child_defense,
                        "checked_states": pair_count}
    targets = mapped_targets(size, core["targets"], core_cells)
    components = [{"cells": list(core_cells), "certificate": core}]
    for pair in pairs:
        targets.append(sum(1 << i for i in pair))
        components.append({"cells": list(pair), "certificate": deepcopy(pair_certificate)})
    result = {"targets": sorted(targets), "components": components,
              "checked_states": count + len(pairs) * pair_count}
    verify_defense(size, result)
    return result
