"""Small, relabelling-invariant Maker forcing trees.

The routines in this module know nothing about lattice geometry.  A target
family is a tuple of bit masks on a finite board.  ``find_forcing_tree`` finds
an explicit Maker strategy using at most a prescribed number of Maker moves,
while ``enumerate_embeddings`` transports an abstract target hypergraph into
a concrete mask alphabet.
"""

from __future__ import annotations

from functools import cache
from itertools import permutations


def atom_counts(targets: tuple[int, ...]) -> tuple[int, ...]:
    """Return labelled Venn-atom counts for a target family."""
    if not targets or any(type(mask) is not int or mask <= 0 for mask in targets):
        raise ValueError("targets must be nonempty positive masks")
    counts = [0] * (1 << len(targets))
    union = 0
    for mask in targets:
        union |= mask
    while union:
        point = union & -union
        code = sum(1 << index for index, mask in enumerate(targets) if mask & point)
        counts[code] += 1
        union -= point
    return tuple(counts[1:])


def canonical_incidence(targets: tuple[int, ...]) -> tuple[int, ...]:
    """Canonical Venn-atom signature, modulo permutation of the targets."""
    targets = tuple(targets)
    return min(atom_counts(tuple(targets[index] for index in order))
               for order in permutations(range(len(targets))))


def targets_from_atoms(counts: tuple[int, ...]) -> tuple[int, ...]:
    """Build a canonical labelled target family from Venn-atom counts."""
    if not counts or len(counts) + 1 & len(counts):
        raise ValueError("atom vector length must be one below a power of two")
    target_count = (len(counts) + 1).bit_length() - 1
    if any(type(value) is not int or value < 0 for value in counts):
        raise ValueError("atom counts must be nonnegative integers")
    targets = [0] * target_count
    vertex = 0
    for code, multiplicity in enumerate(counts, 1):
        for _ in range(multiplicity):
            for index in range(target_count):
                if code & 1 << index:
                    targets[index] |= 1 << vertex
            vertex += 1
    if not targets or any(mask == 0 for mask in targets):
        raise ValueError("every abstract target must be nonempty")
    return tuple(targets)


def find_forcing_tree(
    board_size: int,
    targets: tuple[int, ...],
    max_maker_moves: int,
):
    """Find an explicit bounded Maker strategy, treating outside moves as passes.

    Maker only needs to play in the union of the targets.  Breaker may answer at
    every free relevant point or at an arbitrary neutral point.  All neutral
    replies are equivalent, and the caller must provide a board with at least
    ``max_maker_moves`` neutral points when the returned tree uses that branch.
    """
    targets = tuple(sorted(set(targets)))
    if (
        type(board_size) is not int
        or board_size < 1
        or type(max_maker_moves) is not int
        or max_maker_moves < 1
        or not targets
        or any(mask <= 0 or mask >> board_size for mask in targets)
    ):
        raise ValueError("invalid bounded forcing-tree problem")
    union = 0
    for mask in targets:
        union |= mask
    neutral_available = board_size - union.bit_count() >= max_maker_moves

    @cache
    def solve(maker: int, breaker: int, moves_left: int):
        if any(target & ~maker == 0 for target in targets):
            raise ValueError("forcing recursion entered an already won state")
        if moves_left == 0 or all(target & breaker for target in targets):
            return None
        available = union & ~(maker | breaker)
        moves = []
        while available:
            point = available & -available
            available -= point
            moves.append(point.bit_length() - 1)
        for move in moves:
            maker_after = maker | 1 << move
            wins = [index for index, target in enumerate(targets)
                    if target & ~maker_after == 0]
            if wins:
                return {"maker": move, "win_target": wins[0]}
            responses = []
            free = union & ~(maker_after | breaker)
            while free:
                point = free & -free
                free -= point
                responses.append(point.bit_length() - 1)
            if neutral_available:
                responses.append(None)
            branches = []
            for response in responses:
                breaker_after = breaker if response is None else breaker | 1 << response
                child = solve(maker_after, breaker_after, moves_left - 1)
                if child is None:
                    break
                branches.append({"breaker": response, "next": child})
            else:
                return {"maker": move, "branches": branches}
        return None

    return solve(0, 0, max_maker_moves)


def verify_forcing_tree(
    board_size: int,
    targets: tuple[int, ...],
    max_maker_moves: int,
    tree,
) -> int:
    """Check every Breaker branch of a stored forcing tree.

    Returns the number of tree nodes checked.
    """
    targets = tuple(sorted(set(targets)))
    if not targets or any(mask <= 0 or mask >> board_size for mask in targets):
        raise ValueError("invalid forcing-tree targets")
    union = 0
    for mask in targets:
        union |= mask
    neutral_available = board_size - union.bit_count() >= max_maker_moves

    def visit(node, maker, breaker, moves_left):
        if not isinstance(node, dict) or moves_left < 1 or set(node) not in (
            {"maker", "win_target"}, {"maker", "branches"}
        ):
            raise ValueError("invalid forcing-tree node")
        move = node["maker"]
        if (type(move) is not int or move not in range(board_size)
                or not (union & 1 << move) or (maker | breaker) & 1 << move):
            raise ValueError("illegal Maker move in forcing tree")
        maker_after = maker | 1 << move
        if "win_target" in node:
            target = node["win_target"]
            if (type(target) is not int or target not in range(len(targets))
                    or targets[target] & ~maker_after):
                raise ValueError("forcing-tree leaf does not complete its target")
            return 1
        if any(target & ~maker_after == 0 for target in targets):
            raise ValueError("forcing tree continued after Maker had won")
        expected = []
        free = union & ~(maker_after | breaker)
        while free:
            point = free & -free
            free -= point
            expected.append(point.bit_length() - 1)
        if neutral_available:
            expected.append(None)
        branches = node["branches"]
        if (not isinstance(branches, list)
                or [branch.get("breaker") for branch in branches] != expected
                or any(set(branch) != {"breaker", "next"} for branch in branches)):
            raise ValueError("forcing tree omits or duplicates a Breaker response")
        total = 1
        for branch in branches:
            response = branch["breaker"]
            breaker_after = breaker if response is None else breaker | 1 << response
            total += visit(
                branch["next"], maker_after, breaker_after, moves_left - 1
            )
        return total

    return visit(tree, 0, 0, max_maker_moves)


def _labelled_embedding_map(
    abstract_targets: tuple[int, ...], actual_targets: tuple[int, ...]
) -> tuple[int, ...] | None:
    """Return one abstract-vertex to actual-vertex map for a labelled embedding."""
    if len(abstract_targets) != len(actual_targets):
        return None
    if atom_counts(abstract_targets) != atom_counts(actual_targets):
        return None
    abstract_union = 0
    actual_union = 0
    for mask in abstract_targets:
        abstract_union |= mask
    for mask in actual_targets:
        actual_union |= mask
    by_code_abstract = {}
    while abstract_union:
        point = abstract_union & -abstract_union
        abstract_union -= point
        code = sum(1 << index for index, mask in enumerate(abstract_targets)
                   if mask & point)
        by_code_abstract.setdefault(code, []).append(point.bit_length() - 1)
    by_code_actual = {}
    while actual_union:
        point = actual_union & -actual_union
        actual_union -= point
        code = sum(1 << index for index, mask in enumerate(actual_targets)
                   if mask & point)
        by_code_actual.setdefault(code, []).append(point.bit_length() - 1)
    if by_code_abstract.keys() != by_code_actual.keys():
        return None
    mapping = [None] * sum(len(values) for values in by_code_abstract.values())
    for code in sorted(by_code_abstract):
        left = sorted(by_code_abstract[code])
        right = sorted(by_code_actual[code])
        if len(left) != len(right):
            return None
        for source, destination in zip(left, right, strict=True):
            mapping[source] = destination
    return tuple(mapping)


def enumerate_embeddings(
    pool: tuple[int, ...], abstract_targets: tuple[int, ...]
) -> tuple[dict, ...]:
    """Enumerate every concrete target-family embedding in ``pool``.

    Families are deduplicated as clauses.  ``edge_masks`` records one labelled
    hypergraph isomorphism and ``vertex_map`` records a concrete cell relabelling.
    """
    pool = tuple(sorted(set(pool)))
    abstract_targets = tuple(abstract_targets)
    if not pool or not abstract_targets:
        return ()
    candidates = {
        index: tuple(mask for mask in pool
                     if mask.bit_count() == abstract_targets[index].bit_count())
        for index in range(len(abstract_targets))
    }
    pair_sizes = {
        (left, right): (abstract_targets[left] & abstract_targets[right]).bit_count()
        for left in range(len(abstract_targets))
        for right in range(left)
    }
    found = {}

    def extend(assigned):
        if len(assigned) == len(abstract_targets):
            actual = tuple(assigned[index] for index in range(len(abstract_targets)))
            mapping = _labelled_embedding_map(abstract_targets, actual)
            if mapping is None:
                return
            family = tuple(sorted(actual))
            record = {"edge_masks": list(actual), "vertex_map": list(mapping)}
            old = found.get(family)
            if old is None or tuple(record["edge_masks"]) < tuple(old["edge_masks"]):
                found[family] = record
            return
        remaining = [index for index in range(len(abstract_targets))
                     if index not in assigned]

        def viable(index):
            rows = []
            for mask in candidates[index]:
                if mask in assigned.values():
                    continue
                if all(
                    (mask & old_mask).bit_count()
                    == pair_sizes[max(index, old_index), min(index, old_index)]
                    for old_index, old_mask in assigned.items()
                ):
                    rows.append(mask)
            return rows

        choices = [(viable(index), index) for index in remaining]
        rows, index = min(choices, key=lambda item: (len(item[0]), item[1]))
        for mask in rows:
            assigned[index] = mask
            extend(assigned)
            del assigned[index]

    extend({})
    return tuple({"targets": list(family), **found[family]} for family in sorted(found))
