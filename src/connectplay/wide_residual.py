"""Independent 2--64 cell checker with exact dyadic potential leaves.

The residual game consists of its live, inclusion-minimal target remainders,
plus the exact number of empty cells. Vertices of the hypergraph are empty
cells; the other empty cells are legal neutral moves. Vertices are relabelled
in increasing order after every move. Since the original board is even, an
even number of remaining cells means that Black is next.

The checker quantifies over every active cell, including incidence twins, and
one neutral move whenever any such cell exists. It uses ordinary Python sets
for hyperedge reduction and updates and does not invoke a game oracle.
"""

from pathlib import Path

from connectplay.block_native import NativeLocalGame
from connectplay.block_search import LocalGame

FORMAT = "residual-hypergraph-potential64-v1"


def _family(masks):
    return frozenset(
        frozenset(i for i in range(mask.bit_length()) if mask & (1 << i)) for mask in masks
    )


def _normalize(family):
    minimal = [edge for edge in family if not any(other < edge for other in family)]
    vertices = sorted(set().union(*minimal))
    relabel = {vertex: i for i, vertex in enumerate(vertices)}
    return tuple(sorted(sum(1 << relabel[v] for v in edge) for edge in minimal))


def _validated_targets(size, targets):
    if not isinstance(targets, (list, tuple)) or any(
        type(mask) is not int or mask <= 0 or mask >> size for mask in targets
    ):
        raise ValueError("invalid residual certificate targets")
    return _normalize(_family(targets))


def potential_safe(empty_count, edges):
    """Sufficient defense predicate using exact integers, never floating point.

    At Breaker's turn, Phi=sum(2**-len(edge))<1 is sufficient: take a
    vertex of largest incident weight. The next Maker move can increase Phi
    by no more than that removed weight. Thus Phi before every Breaker move
    remains <1, while a completed target has weight 1.
    At Maker's turn we bound all possible first moves by Phi+max_incidence.
    Neutral moves have incidence zero. Inclusion minimization only lowers Phi.
    """
    family = _family(edges)
    if not family:
        return True
    if frozenset() in family:
        return False
    exponent = max(map(len, family))
    weights = {edge: 1 << (exponent - len(edge)) for edge in family}
    total = sum(weights.values())
    if empty_count % 2 == 0:
        vertices = set().union(*family)
        total += max(sum(w for edge, w in weights.items() if v in edge) for v in vertices)
    return total < 1 << exponent


def replay_wide_residual(size, targets, certificate, defender):
    """Check a residual strategy DAG and return its reached state count.

    Input rows are [empty_count, sorted_dense_edge_masks, chosen_vertex]. A
    chosen_vertex of -1 means an empty cell outside every residual target.
    Rows only describe choices for the side whose winning strategy is claimed.
    All moves of the other side are generated and checked independently.
    """
    if type(size) is not int or size < 2 or size > 64 or size % 2:
        raise ValueError("residual certificate needs an even board of 2 to 64 cells")
    if type(defender) is not bool:
        raise ValueError("invalid residual certificate side")
    root = _validated_targets(size, targets)
    if not isinstance(certificate, dict) or certificate.get("format") != FORMAT:
        raise ValueError("invalid residual certificate format")
    if certificate.get("size") != size or certificate.get("defender") is not defender:
        raise ValueError("residual certificate board or side mismatch")
    if _validated_targets(size, certificate.get("targets")) != root:
        raise ValueError("residual certificate target mismatch")
    rows = certificate.get("choices")
    if not isinstance(rows, list):
        raise ValueError("missing residual choices")
    choices = {}
    for row in rows:
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            raise ValueError("invalid residual choice row")
        empty_count, edges, move = row
        if type(empty_count) is not int or not 0 < empty_count <= size:
            raise ValueError("invalid residual empty-cell count")
        if (empty_count % 2 == 0) == defender:
            raise ValueError("residual choice recorded for the wrong player")
        canonical = _validated_targets(empty_count, edges)
        if not canonical or tuple(edges) != canonical:
            raise ValueError("noncanonical or terminal residual choice state")
        active = set().union(*_family(edges))
        if len(active) > empty_count or type(move) is not int:
            raise ValueError("invalid residual choice move")
        if move not in active and not (move == -1 and len(active) < empty_count):
            raise ValueError("residual choice is not an available cell")
        key = empty_count, canonical
        if key in choices:
            raise ValueError("duplicate residual choice state")
        choices[key] = move

    seen, used = set(), set()

    def visit(empty_count, edges):
        key = empty_count, edges
        if key in seen:
            return
        seen.add(key)
        if 0 in edges:
            if defender:
                raise ValueError("Black completed a residual target")
            return
        if not edges:
            if not defender:
                raise ValueError("residual attack reached a safe state")
            return
        if empty_count <= 0:
            raise ValueError("nonterminal exhausted residual board")
        family = _family(edges)
        active = set().union(*family)
        if len(active) > empty_count:
            raise ValueError("too many active vertices for the residual board")
        if potential_safe(empty_count, edges):
            if not defender:
                raise ValueError("residual attack reached a certified potential defense")
            return
        black_turn = empty_count % 2 == 0
        if black_turn != defender:
            if key not in choices:
                raise ValueError("missing residual certificate choice")
            used.add(key)
            moves = [choices[key]]
        else:
            moves = sorted(active)
            if len(active) < empty_count:
                moves.append(-1)
        for move in moves:
            if black_turn:
                after = frozenset(edge - {move} for edge in family)
            else:
                after = frozenset(edge for edge in family if move not in edge)
            visit(empty_count - 1, _normalize(after))

    visit(size, root)
    if used != choices.keys():
        raise ValueError("unreachable residual certificate choices")
    return len(seen)


class WideResidualLocalGame(NativeLocalGame):
    """Native-compatible oracle whose proof is a residual hypergraph DAG."""

    def __init__(
        self, size, targets, max_states=5_000_000, *, binary: Path, deadline=None,
        process_timeout=120,
    ):
        normalized = LocalGame(size, targets, max_states)
        if size > 64 or max_states < 0:
            raise ValueError("residual solver needs at most 64 cells and a nonnegative budget")
        if process_timeout <= 0:
            raise ValueError("residual process timeout must be positive")
        self.size = size
        self.targets = normalized.targets
        self.max_states = max_states
        self.binary = binary
        self.visited = 0
        self.value = None
        self.deadline = deadline
        self.process_timeout = process_timeout

    def certificate(self, defender):
        result = self._run(2)
        if (result["status"] == "safe") != defender:
            raise ValueError("residual certificate has the wrong side")
        if result.get("certificate_format") != FORMAT:
            raise ValueError("native oracle did not return a residual certificate")
        return {
            "format": FORMAT,
            "size": self.size,
            "targets": list(self.targets),
            "defender": defender,
            "choices": result["residual_choices"],
        }
