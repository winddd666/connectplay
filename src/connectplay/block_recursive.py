"""Compile short forced-reply and branching arguments to ordinary attack certificates."""

from functools import reduce
from itertools import combinations
from operator import and_
from time import monotonic

from connectplay.block_search import SearchLimit, TemplateLimit, bits


def find_proof(targets, depth=5, *, max_nodes=50_000, deadline=None):
    targets = tuple(sorted(set(targets)))
    memo = {}
    visited = 0

    def visit(black, white, remaining):
        nonlocal visited
        if deadline is not None and monotonic() >= deadline:
            raise TemplateLimit("recursive rule time budget exhausted")
        key = black, white, remaining
        if key in memo:
            return memo[key]
        visited += 1
        if visited > max_nodes:
            raise SearchLimit("recursive rule node budget exhausted")
        live = [(t, t & ~black) for t in targets if not t & white]
        for t, residual in live:
            if residual.bit_count() == 1:
                return {"kind": "finish", "targets": [t]}
        pairs = [(t, r) for t, r in live if r.bit_count() == 2]
        for (a, ra), (b, rb) in combinations(pairs, 2):
            if ra != rb and ra & rb:
                return {"kind": "fork", "targets": [a, b]}
        support = 0
        for _, residual in live:
            support |= residual
        for center in bits(support):
            residual = [(t, r & ~center) for t, r in live]
            reduced_pairs = [(t, r) for t, r in residual if r.bit_count() == 2]
            wings = []
            for (a, ra), (b, rb) in combinations(reduced_pairs, 2):
                if ra != rb and ra & rb:
                    wings.append((ra | rb, {"kind": "fork", "targets": [a, b]}))
            for t, triple in residual:
                if triple.bit_count() != 3:
                    continue
                crossing = [(a, r) for a, r in reduced_pairs if (r & triple).bit_count() == 1]
                for (a, ra), (b, rb) in combinations(crossing, 2):
                    if not ra & rb:
                        wings.append((ra | rb | triple,
                                      {"kind": "pair_triple", "targets": [t, a, b]}))
            triples = [(t, r) for t, r in residual if r.bit_count() == 3]
            for (a, ra), (b, rb) in combinations(triples, 2):
                common = ra & rb
                if common.bit_count() != 2:
                    continue
                for target, pair in reduced_pairs:
                    move = pair & common
                    if move.bit_count() == 1 and pair & (ra | rb) == move:
                        wings.append((pair | ra | rb, {
                            "kind": "forced_pair", "move": move.bit_length() - 1,
                            "reply": (pair ^ move).bit_length() - 1, "targets": [target],
                            "then": {"kind": "fork", "targets": [a, b]},
                        }))
            # White can hit every wing in one move only at a common support point.
            if wings and not reduce(and_, (s for s, _ in wings)):
                for wing in wings.copy():
                    smaller = wings.copy()
                    smaller.remove(wing)
                    if smaller and not reduce(and_, (s for s, _ in smaller)):
                        wings = smaller
                return {"kind": "center_split", "move": center.bit_length() - 1,
                        "wings": [w for _, w in wings]}
        if remaining:
            for target, pair in pairs:
                for move in bits(pair):
                    child = visit(black | move, white | (pair ^ move), remaining - 1)
                    if child:
                        proof = {"kind": "forced_pair", "move": move.bit_length() - 1,
                                 "reply": (pair ^ move).bit_length() - 1,
                                 "targets": [target], "then": child}
                        memo[key] = proof
                        return proof
        memo[key] = None
        return None

    return visit(0, 0, depth)


def proof_targets(proof):
    targets = set(proof.get("targets", ()))
    if "then" in proof:
        targets.update(proof_targets(proof["then"]))
    for wing in proof.get("wings", ()):
        targets.update(proof_targets(wing))
    return sorted(targets)


def compile_attack(size, proof, *, max_states=200_000, deadline=None):
    """Expand every legal White reply; verification still uses replay_local."""
    full = (1 << size) - 1
    targets = proof_targets(proof)
    if any(t <= 0 or t & ~full for t in targets):
        raise ValueError("invalid structural target")
    choices = {}

    def visit(black, white, node):
        if deadline is not None and monotonic() >= deadline:
            raise TemplateLimit("structural certificate time budget exhausted")
        if any(t & black == t for t in targets) or (black, white) in choices:
            return
        if len(choices) >= max_states:
            raise SearchLimit("structural certificate state budget exhausted")
        threats = [t & ~black for t in targets if not t & white and (t & ~black).bit_count() == 1]
        if threats:
            move = threats[0]
        elif node["kind"] in ("forced_pair", "center_split"):
            move = 1 << node["move"]
        elif node["kind"] == "fork":
            a, b = [t & ~black for t in node["targets"]]
            move = a & b
        elif node["kind"] == "pair_triple":
            triple, pair, _other = [t & ~black for t in node["targets"]]
            move = triple & pair
        else:
            raise ValueError("structural proof has no winning move")
        if move.bit_count() != 1 or move & (black | white) or move & ~full:
            raise ValueError("illegal structural move")
        choices[black, white] = move.bit_length() - 1
        after = black | move
        if any(t & after == t for t in targets):
            return
        for reply in bits(full ^ (after | white)):
            child = node
            if node["kind"] == "forced_pair" and reply == 1 << node["reply"]:
                child = node["then"]
            elif node["kind"] == "center_split":
                child = next((w for w in node["wings"]
                              if all(not t & (white | reply) for t in proof_targets(w))), None)
                if child is None:
                    raise ValueError("White hits every structural wing")
            elif node["kind"] == "pair_triple":
                child = {"kind": "fork", "targets": [node["targets"][0], node["targets"][2]]}
            visit(after, white | reply, child)

    visit(0, 0, proof)
    return [[b, w, m] for (b, w), m in sorted(choices.items())]
