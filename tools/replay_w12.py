"""Audit the W=12, cyclic L=3 attack and its transfer to longer targets.

Only replays the supplied Black move sequences. This is not a solver for TRUE.
See docs/G7_W12_REPLAY.md for the scope of the counterstrategies.
"""

from collections import Counter
from functools import reduce
from operator import or_
from pathlib import Path

from tools.audit_slanted_strip import verify

DATA = Path(__file__).resolve().parents[1] / "certificates/g7-w12-replay/cyclic3.txt"
BOARD = (1 << 36) - 1
NAMES = ("H", "H-center", "H", "D+", "D+-center", "D+", "V", "V", "V", "V", "D-", "D-", "D-")
EXAMPLE = (31, 20, 28, 3, 17, 0, 6)


def geometry():
    """Return the original edge order and the four alternatives for each central edge."""
    edges, long_edges = [], {}
    for y in range(3):
        for dr, dy, starts in (
            (1, 0, (0, 4, 8)),
            (1, -1, (0, 4, 8)),
            (2, -1, (0, 1, 4, 5)),
            (3, -1, (0, 1, 2)),
        ):
            for start in starts:
                if dr == 1 and start == 4:
                    # Anchor at r=4. A D+ seven starts on a different row for each offset.
                    long_edges[len(edges)] = [
                        sum(1 << (12 * ((y + (r - 4) * dy) % 3) + r) for r in range(a, a + 7))
                        for a in range(1, 5)
                    ]
                edges.append(sum(1 << (12 * ((y + i * dy) % 3) + start + i * dr) for i in range(4)))
    return edges, long_edges


EDGES, LONG = geometry()
TRUE = [e for i, short in enumerate(EDGES) for e in LONG.get(i, [short])]


def bits(mask):
    while mask:
        yield (mask & -mask).bit_length() - 1
        mask &= mask - 1


def load():
    header, *lines = DATA.read_text().splitlines()
    if header != "W12_4U_cyc_L3 BLACK 1087795 first_move=31 zone_cells=36":
        raise ValueError("unexpected run")
    rows = [list(map(int, line.removeprefix("DAG ").split())) for line in lines]
    plan = verify(EDGES, rows)
    if len(rows) != 27936 or rows[-1][0] != 31 or plan.edges.bit_count() != 39 or plan.depth != 18:
        raise ValueError("run does not match the recorded proof")
    free = []
    for x, *kids in rows:
        free.append((1 << x) | reduce(or_, (free[k] for k in kids if k >= 0), 0))
    return rows, free


def check_example(rows, free):
    """Each White reply leaves just one child under the original support rule."""
    i = len(rows) - 1
    b = w = 0
    for t, x in enumerate(EXAMPLE):
        if (b | w) >> x & 1:
            raise ValueError("occupied cell")
        if t % 2:
            w |= 1 << x
            (i,) = [k for k in rows[i][1:] if k >= 0 and not w & free[k]]
        else:
            b |= 1 << x
            if rows[i][0] != x:
                raise ValueError("example deviated from DAG")
    if rows[i] != [6, -31] or not all(w & e for e in LONG[30]):
        raise ValueError("central D+ not blocked")
    if any(not e & w and (e & ~b).bit_count() <= 1 for e in TRUE):
        raise ValueError("TRUE win or immediate threat")


def expand(rows, free):
    """One legal history per DAG path, plus a trie indexed ONLY by Black's moves."""
    stats, root = Counter(), {}

    def visit(i, b, w, parent):
        x, *kids = rows[i]
        b |= 1 << x
        node = parent.setdefault(x, {})
        if kids[0] < 0:
            j = -1 - kids[0]
            stats[NAMES[j % 13]] += 1
            stats["paths"] += 1
            if j in LONG:
                if any(e & b == e for e in TRUE):
                    stats["already TRUE"] += 1
                    return
                stats["lost " + NAMES[j % 13]] += 1
                filled = {k % 13 for k in LONG if b & EDGES[k] == EDGES[k]}
                if filled == {1}:
                    stats["lost if only H relaxed"] += 1
                elif filled == {4}:
                    stats["lost if only D+ relaxed"] += 1
                else:
                    stats["lost only if both relaxed"] += 1
                # Counts above depend only on the Black sequence.
                # The following diagnostics depend on the sampled White history.
                threats = {e & ~b for e in TRUE if not e & w and (e & ~b).bit_count() == 1}
                closed = all(e & w for e in LONG[j])
                stats[("quiet", "single", "fork")[min(len(threats), 2)], closed] += 1
            return
        remaining = BOARD & ~(b | w)
        for k in kids:
            compatible = remaining & ~free[k]
            if not compatible:
                raise ValueError("unreachable child for canonical replay")
            visit(k, b, w | (compatible & -compatible), node)
            remaining &= free[k]
        if remaining:
            raise ValueError("missing White move")

    visit(len(rows) - 1, 0, 0, root)
    return stats, root


def counterplans(root, edges):
    """Allow Black to switch freely at shared prefixes and to finish off-script.

    At each White turn, an unblocked target with one missing point forces that
    reply even if the winning move isn't in the trie. A dead prefix is a stop
    only for this restricted game. Return independently replayed White plans.
    """
    (opening,) = root
    first = 1 << opening

    def defend(node, b, w, fixed=None):
        forced = 0
        for e in edges:
            if e & w:
                continue
            rem = e & ~b
            if not rem:
                return None
            if rem.bit_count() == 1:
                forced |= rem
        if forced.bit_count() > 1:
            return None
        legal = BOARD & ~(b | w)
        if not forced and not any(legal >> x & 1 for x in node):
            return ()
        choices = forced or legal
        if fixed is not None:
            choices &= 1 << fixed
        direct = sum(1 << x for x in node) & choices
        for y in (*bits(direct), *bits(choices ^ direct)):
            after = w | (1 << y)
            replies = {}
            for x, sub in node.items():
                if after >> x & 1:
                    continue
                child = defend(sub, b | (1 << x), after)
                if child is None:
                    break
                replies[x] = child
            else:
                return y, replies
        return None

    def check(node, b, w, plan):
        if any(b & e == e for e in edges):
            raise ValueError("Black already won")
        if plan:
            y, replies = plan
            if (b | w) >> y & 1:
                raise ValueError("illegal White reply")
            w |= 1 << y
        else:
            replies = {}
        if any(not w & e and (e & ~b).bit_count() == 1 for e in edges):
            raise ValueError("Black can finish in one")
        if replies.keys() != {x for x in node if not (w >> x) & 1}:
            raise ValueError("missing continuation")
        for x, child in replies.items():
            check(node[x], b | (1 << x), w, child)

    plans = {}
    for y in bits(BOARD ^ first):
        plan = defend(root[opening], first, 0, y)
        if plan is None:
            raise ValueError(f"no counterplan for {y}")
        check(root[opening], first, 0, plan)
        plans[y] = plan
    return plans


def main():
    rows, free = load()
    check_example(rows, free)
    stats, trie = expand(rows, free)
    print(f"verified {len(rows)} nodes, {stats['paths']} paths")
    for key, value in stats.items():
        print(key, value)
    for name, keep in [("TRUE", None), ("relax H", 4), ("relax D+", 1)]:
        edges = TRUE + [EDGES[j] for j in LONG if j % 13 == keep]
        plans = counterplans(trie, edges)
        print(name, len(plans), "verified first replies against trace plus immediate finishes")


if __name__ == "__main__":
    main()
