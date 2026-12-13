"""Compose finite Maker-Breaker games by spending a reply on a shared target.

Masks in a state are still-empty portions of targets. A hard target must be
blocked before Maker fills it. A soft target has its own optional cancellation
action for Breaker, usable even on the reply to its last stone. See
docs/G7_RESPONSE_TRANSFER.md for the physical interpretation and proof.
"""

from functools import cache
from itertools import product


def bits(mask):
    while mask:
        yield mask & -mask
        mask &= mask - 1


def canonical(hard, soft=()):
    # A hard subtarget protects its supersets. Two identical soft masks
    # can refer to different neighbors and cannot be merged.
    minimal = []
    for e in sorted(set(hard), key=lambda m: (m.bit_count(), m)):
        if not any(t & e == t for t in minimal):
            minimal.append(e)
    return tuple(minimal), tuple(sorted(soft))


def block(edges, white):
    return tuple(e for e in edges if not e & white)


def ordered_cells(edges):
    weights = {}
    for e in edges:
        for b in bits(e):
            weights[b] = weights.get(b, 0) + 8 ** max(0, 7 - e.bit_count())
    return sorted(weights, key=lambda b: (-weights[b], b))


@cache
def _win(hard, soft):
    if 0 in soft or any(e.bit_count() < 2 for e in hard):
        return False
    if soft and not _win(hard, ()):
        return False
    return all(_reply(hard, soft, b) is not None for b in ordered_cells(hard + soft))


def _reply(hard, soft, b):
    h = tuple(e & ~b for e in hard)
    s = tuple(e & ~b for e in soft)
    for i in range(len(s)):
        if _win(*canonical(h, s[:i] + s[i + 1 :])):
            return "transfer", i
    if 0 not in s:
        for w in ordered_cells(h + s):
            if _win(*canonical(block(h, w), block(s, w))):
                return "play", w
    return None


def reply(hard, soft, black_bit):
    """Use masks from BEFORE Black's move. Return a physical bit, a soft
    obligation index to discharge in its partner, or idle for an irrelevant move.
    The caller tracks the association of soft indices with real shared targets.
    """
    hard, soft = tuple(hard), tuple(soft)
    if black_bit <= 0 or black_bit.bit_count() != 1 or not safe(hard, soft):
        raise ValueError("need one black bit and a safe local state")
    if not any(e & black_bit for e in hard + soft):
        return "idle", None
    return _reply(hard, soft, black_bit)


def safe(hard, soft=()):
    """Exact local decision. A cleared hard/soft family is a safe terminal."""
    state = canonical(hard, soft)
    if any(e < 0 for family in state for e in family):
        raise ValueError("invalid mask")
    return _win(*state)


def strength(hard, soft, edge):
    """An extra projection is independently safe, transferable, or forced."""
    if not safe(hard, soft):
        return "lost"
    if safe((*hard, edge), soft):
        return "strong"
    return "flexible" if safe(hard, (*soft, edge)) else "tight"


def split_options(family, left):
    """Find sufficient allocations for two blocks, even with multiple links.

    0/1 assigns to one block; 2 denotes a shared obligation. No answer does
    not imply an attack on cyclic incidences.
    """
    sides = (left, ~left)
    base = [tuple(e for e in family if not e & ~side) for side in sides]
    links = [e for e in family if e & left and e & ~left]
    if not all(safe(h) for h in base):
        return
    options = []
    for e in links:
        levels = [strength(base[i], (), e & sides[i]) for i in range(2)]
        modes = [i for i, level in enumerate(levels) if level == "strong"]
        if "tight" not in levels:
            modes.append(2)
        if not modes:
            return
        options.append(modes)
    for allocation in sorted(product(*options), key=lambda v: v.count(2)):
        tasks = []
        for i in range(2):
            labels = list(zip(links, allocation, strict=True))
            hard = (*base[i], *(e & sides[i] for e, m in labels if m == i))
            soft = tuple(e & sides[i] for e, m in labels if m == 2)
            if not safe(hard, soft):
                break
            tasks.append((hard, soft))
        else:
            yield allocation, tasks


def forest_safe(blocks, edges):
    """Exact decision if the block / crossing-target bipartite graph is a forest.

    Input uses global physical bit positions. Raise on cycles, including two
    parallel crossing targets between the same pair of blocks.
    """
    used = 0
    for mask in blocks:
        if mask <= 0 or used & mask:
            raise ValueError("blocks must be nonempty and disjoint")
        used |= mask
    local = [[] for _ in blocks]
    incidence = [[] for _ in blocks]
    neighbors = {}
    for j, edge in enumerate(edges):
        if edge <= 0 or edge & ~used:
            raise ValueError("invalid edge")
        parts = [i for i, mask in enumerate(blocks) if mask & edge]
        if len(parts) == 1:
            local[parts[0]].append(edge)
        else:
            neighbors[j] = parts
            for i in parts:
                incidence[i].append(j)

    seen = set()

    def fold(i, parent):
        if i in seen:
            raise ValueError("cyclic incidence")
        seen.add(i)
        hard, soft = local[i].copy(), []
        lost = False
        for j in incidence[i]:
            if j == parent:
                continue
            levels = [fold(k, j) for k in neighbors[j] if k != i]
            lost |= "lost" in levels
            if "strong" in levels or levels.count("flexible") >= 2:
                continue
            target = edges[j] & blocks[i]
            (soft if "flexible" in levels else hard).append(target)
        if lost or not safe(hard, soft):
            return "lost"
        if parent is None:
            return "safe"
        return strength(hard, soft, edges[parent] & blocks[i])

    roots = [fold(i, None) for i in range(len(blocks)) if i not in seen]
    return "lost" not in roots
