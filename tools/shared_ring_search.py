"""Synthesize and replay strategies coupling copies of the eight-cell ring.

Run from project root with the compiled local_game_residual executable.
All assertions about game values use independent, full-branch residual replay.
"""

import argparse
import json
import subprocess
from collections import defaultdict
from functools import cache
from itertools import combinations, product
from pathlib import Path

import z3

from connectplay.block_residual import FORMAT, replay_residual
from connectplay.lattice_shape_scope import index_lattices, residue
from connectplay.response_transfer import canonical
from connectplay.shared_ring import TARGETS, locate
from tools.audit_shared_ring import mask, window

BASE = tuple(map(mask, TARGETS))
GAPS = (22, 23)
ORIGIN = (0, 0)


@cache
def pieces(i):
    d, start = divmod(i, 8)
    parts = defaultdict(int)
    for point in window(start, 0, d):
        (x, y), label = locate(*point)
        parts[(x - 2 * y) // 8, y] |= 1 << label
    return dict(sorted(parts.items()))


def offsets():
    return sorted(
        {(p - x, q - y) for i in range(32) for (x, y), (p, q) in combinations(pieces(i), 2)}
    )


def grouped(tiles, lattice):
    """Generate physical lines. Equal residue is not equal physical block."""
    a, _, c = lattice
    owner = {residue(t, lattice): (j, *t) for j, t in enumerate(tiles)}
    if len(owner) != a * c or len(tiles) != a * c:
        raise ValueError("not a fundamental domain")
    lines = {}
    for i, u, v in product(range(32), range(a), range(c)):
        parts = defaultdict(int)
        for (x, y), m in pieces(i).items():
            j, p, q = owner[residue((x + u, y + v), lattice)]
            parts[x + u - p, y + v - q] |= m << (8 * j)
        lines[i, u, v] = frozenset(m for m in parts.values() if m.bit_count() > 1)
    return lines


def pair_domains():
    for delta in offsets():
        tiles = ORIGIN, delta
        for lat in index_lattices(2):
            if residue(delta, lat) != ORIGIN:
                yield tiles, lat


def patch(tiles):
    """All complete intersections with windows not protected outside the patch."""
    inside = {p: i for i, p in enumerate(tiles)}
    old, new = set(), set()
    for i in range(32):
        parts = pieces(i)
        for dx, dy in {(a - x, b - y) for a, b in tiles for x, y in parts}:
            target = 0
            for (x, y), m in parts.items():
                j = inside.get((x + dx, y + dy))
                if j is not None:
                    target |= m << (8 * j)
                elif any(t & m == t for t in BASE):
                    break
            else:
                (new if i in GAPS else old).add(target)
    return canonical(old)[0], tuple(
        sorted(m for m in new if m.bit_count() >= 2 and not any(m != t and m & t == m for t in new))
    )


def patches(maximum):
    step = offsets()
    delta = step + [(-x, -y) for x, y in step]
    shapes = {(ORIGIN,)}
    for n in range(1, maximum + 1):
        yield n, sorted(shapes)
        if n == maximum:
            break
        following = set()
        for shape in shapes:
            for x, y in shape:
                for u, v in delta:
                    t = x + u, y + v
                    if t not in shape:
                        first = min(t, shape[0])
                        following.add(
                            tuple(sorted((p - first[0], q - first[1]) for p, q in (*shape, t)))
                        )
        shapes = following


class Oracle:
    def __init__(self, binary):
        self.proc = subprocess.Popen([str(binary.resolve())], text=True, stdin=-1, stdout=-1)
        self.checked = 0
        self.states = 0

    def query(self, n, f, budget, proof=False):
        print(n, budget, 2 if proof else 0, len(f), *f, file=self.proc.stdin, flush=True)
        return json.loads(self.proc.stdout.readline())

    @cache
    def status(self, n, f, budget):
        return self.query(n, f, budget)["status"]

    @cache
    def verify(self, n, f):
        r = self.query(n, f, 600000, True)
        if r["status"] == "unknown":
            raise RuntimeError(f"incomplete solve {n} {f}")
        ok = r["status"] == "safe"
        proof = dict(
            format=FORMAT, size=n, defender=ok, targets=list(f), choices=r["residual_choices"]
        )
        self.states += replay_residual(n, f, proof, ok)
        self.checked += 1
        return ok

    def close(self):
        self.proc.stdin.close()
        if self.proc.wait():
            raise RuntimeError("native solver failed")
        self.proc.stdout.close()


def pair_search(oracle, tiles, lattice, threshold=61, require_gain=False):
    grid = grouped(tiles, lattice)
    solver = z3.Solver()
    var = {m: z3.Bool(f"m{m}") for row in grid.values() for m in row}
    for e in var:
        for t in var:
            if e != t and e & t == e:
                solver.add(z3.Implies(var[e], var[t]))
    cover = {i: z3.Or([var[m] for m in row]) for i, row in grid.items()}
    ordered = [v for flag in (False, True) for (i, _, _), v in cover.items() if (i in GAPS) == flag]
    solver.add(z3.PbGe([(v, 1) for v in ordered], threshold))
    if require_gain:
        solver.add(z3.Or(*ordered[-4:]))
    cores = []
    while True:
        verdict = solver.check()
        if verdict == z3.unsat:
            return cores, None
        if verdict != z3.sat:
            raise RuntimeError("SMT result unknown")
        assignment = solver.model()
        family = canonical(m for m in var if z3.is_true(assignment[var[m]]))[0]
        if oracle.status(16, family, 600000) == "safe":
            if not oracle.verify(16, family):
                raise ValueError("invalid positive answer")
            return cores, family
        core = family
        for m in family:
            reduced = tuple(e for e in core if e != m)
            if oracle.status(16, reduced, 5000) == "unsafe":
                core = reduced
        if oracle.verify(16, core):
            raise ValueError("invalid negative answer")
        cores.append(core)
        solver.add(z3.Or([z3.Not(var[m]) for m in core]))


def check_patches(oracle):
    for n, shapes in patches(4):
        tests = set()
        for tiles in shapes:
            old, gains = patch(tiles)
            for gain in gains:
                f = canonical((*old, gain))[0]
                tests.add(f)
        for f in sorted(tests):
            if oracle.verify(n * 8, f):
                raise ValueError(f"successful repair: {n} {f}")
        print("patch", n, len(shapes), len(tests), oracle.states, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("mode", choices=["pairs", "patches"])
    args = parser.parse_args()
    oracle = Oracle(args.binary)
    try:
        if args.mode == "pairs":
            for tiles, lat in pair_domains():
                cores, witness = pair_search(oracle, tiles, lat)
                print("pair", tiles[1], lat, len(cores), witness, flush=True)
        else:
            check_patches(oracle)
        print("unique replays, states", oracle.checked, oracle.states)
    finally:
        oracle.close()


if __name__ == "__main__":
    main()
