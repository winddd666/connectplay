"""Complete small attacks and source-independent implication between attack families."""

from itertools import combinations

from connectplay.block_grouped import verify_local_certificate


def primitive_families(masks):
    pairs = sorted(mask for mask in set(masks) if mask.bit_count() == 2)
    triples = sorted(mask for mask in set(masks) if mask.bit_count() == 3)
    result = {}
    for first, second in combinations(pairs, 2):
        if first & second:
            targets = tuple(sorted((first, second)))
            result[targets] = {"kind": "overlapping_pairs", "plan": [first & second]}
    for target in triples:
        for first, second in combinations(pairs, 2):
            if (not first & second and (target & first).bit_count() == 1
                    and (target & second).bit_count() == 1):
                targets = tuple(sorted((first, second, target)))
                result[targets] = {"kind": "two_pairs_and_triple",
                                   "plan": [target & first, target & second,
                                            target & ~(first | second)]}
    return result


def construct_attack(size, targets, plan):
    """Branch over every real defender move; never assume a forced reply is obeyed."""
    full = (1 << size) - 1
    if (size < 2 or size % 2 or any(mask <= 0 or mask & ~full for mask in targets)
            or any(bit <= 0 or bit & ~full or bit.bit_count() != 1 for bit in plan)):
        raise ValueError("invalid complete primitive attack input")
    choices = {}

    def visit(black, white):
        if any(target & black == target for target in targets):
            return
        if (black, white) in choices:
            return
        live = [target for target in targets if not target & white]
        if not live:
            raise ValueError("proposed primitive attack reached a defended state")
        immediate = [target & ~black for target in live
                     if (target & ~black).bit_count() == 1]
        available = full ^ (black | white)
        next_plan = [bit for bit in plan if bit & available]
        move = min(immediate) if immediate else next_plan[0] if next_plan else 0
        if not move or not move & available:
            raise ValueError("proposed primitive attack lacks a legal winning plan")
        choices[black, white] = move.bit_length() - 1
        after = black | move
        if not any(target & after == target for target in targets):
            remaining = full ^ (after | white)
            while remaining:
                reply = remaining & -remaining
                remaining ^= reply
                visit(after, white | reply)

    visit(0, 0)
    proof = [[black, white, move] for (black, white), move in sorted(choices.items())]
    states = verify_local_certificate(size, list(targets), proof, False)
    return {"targets": list(targets), "attack": proof, "checked_states": states}


def dominates(stronger, weaker):
    """Protection of weaker implies protection of stronger, so its attack cut is implied."""
    return all(any(small & large == small for small in weaker) for large in stronger)


def attack_antichain(families):
    """Return representatives and an independently checkable implication index."""
    families = sorted({tuple(sorted(set(family))) for family in families},
                      key=lambda family: (len(family), family))
    if any(not family for family in families):
        raise ValueError("an empty unsafe target family cannot have a complete attack")
    kept = []
    for family in families:
        if any(dominates(existing, family) for existing in kept):
            continue
        kept = [existing for existing in kept if not dominates(family, existing)]
        kept.append(family)
    kept.sort()
    implication = {family: next(existing for existing in kept if dominates(existing, family))
                   for family in families}
    return kept, implication
