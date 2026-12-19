from pathlib import Path
from shutil import which
from subprocess import run

import pytest

from connectplay.w12_cyclic import (
    DIRECTIONS,
    W12_TRUE,
    edge_permutations,
    edges,
    orbits,
    vertex_maps,
)

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools/w12_cyc3_cert.cpp"


def test_geometry_and_automorphisms():
    es = edges(3)
    assert len(es) == 57
    intersections = set()
    for dx, dy in [(1, 0), (0, 1), (1, 1), (1, -1)]:
        for x in range(12):
            for y in range(3):
                pieces = {}
                for j in range(7):
                    t = y + j * dy
                    m, r = divmod(x + j * dx - 2 * t, 12)
                    pieces[m] = pieces.get(m, 0) | 1 << (12 * (t % 3) + r)
                intersections.add(max(pieces.values(), key=int.bit_count))
    masks = {sum(1 << v for v in e) for e in es}
    minimal = {e for e in intersections if not any(q != e and q & e == q for q in intersections)}
    assert len(minimal) == 57
    assert masks == minimal

    vmaps = list(vertex_maps(3))
    emaps = edge_permutations(3)
    assert len(vmaps) == len(emaps) == 6
    assert len({tuple(m) for m in emaps}) == 6
    assert orbits(3) == [0, 1, 2, 3, 4, 5]
    assert len({vmap[r] for r in range(6) for vmap in vmaps}) == 36


def test_orientation_dependent_default_tie():
    """The old raw-index tie-break can pick different physical moves per orientation."""
    es = edges(3)
    bit_edges = [sum(1 << v for v in e) for e in es]
    e_maps = edge_permutations(3)
    v_maps = list(vertex_maps(3))
    inverse = [{v: k for k, v in enumerate(vm)} for vm in v_maps]

    def act_edge(g, mask):
        return sum(1 << e_maps[g][i] for i in range(len(es)) if mask >> i & 1)

    def act_vertex(g, mask):
        return sum(1 << v_maps[g][v] for v in range(36) if mask >> v & 1)

    def canonicalize(active, black):
        ca, cb, bg = active, black, 0
        for g in range(1, len(v_maps)):
            a = act_edge(g, active)
            b = act_vertex(g, black)
            if a < ca or (a == ca and b < cb):
                ca, cb, bg = a, b, g
        return ca, cb, bg

    def pick_default(rem, vw):
        y, best = -1, 0
        m = rem
        while m:
            lsb = m & -m
            v = lsb.bit_length() - 1
            m ^= lsb
            if vw[v] + 1 > best:
                best, y = vw[v] + 1, v
        return y

    black_vertices = [0, 1, 5, 11, 7, 28, 34]
    white_vertices = [3, 27, 15, 8, 21, 10, 16]
    active = (1 << len(es)) - 1
    for i, e in enumerate(es):
        if any(v in white_vertices for v in e):
            active &= ~(1 << i)
    black = sum(1 << v for v in black_vertices)
    after = black | (1 << 23)
    live = 0
    for i, e in enumerate(es):
        if active >> i & 1:
            for v in e:
                live |= 1 << v
    rem_opts = 0
    vw = [0] * 36
    for i, e in enumerate(es):
        if not active >> i & 1:
            continue
        r = sum(1 << v for v in e if not (after >> v & 1))
        rem_opts |= r & ~(1 << 23)
        w = 1024 >> r.bit_count()
        for v in range(36):
            if r >> v & 1:
                vw[v] += w

    raw_default = pick_default(rem_opts, vw)
    assert raw_default == 20
    picks = set()
    for g in range(len(v_maps)):
        rem_g = act_vertex(g, rem_opts)
        vw_g = [0] * 36
        for v in range(36):
            vw_g[v_maps[g][v]] = vw[v]
        picks.add(inverse[g][pick_default(rem_g, vw_g)])
    assert picks == {20, 32, 33}
    assert 32 in picks and 33 in picks
    ca, cb, wg = canonicalize(active, after & live)
    assert (ca, cb, wg) == (10169142527365184, 2181369857, 4)


def test_canonical_default_ignores_unused_vertices():
    """Regression: zero-filled vmap padding must not erase canonical vertex 0's weight."""
    es = [sum(1 << v for v in e) for e in edges(3)]
    vmaps = list(vertex_maps(3))
    emaps = edge_permutations(3)

    def act_edges(mask, g):
        return sum(1 << emaps[g][i] for i in range(len(es)) if mask >> i & 1)

    def act_verts(mask, g):
        return sum(1 << vmaps[g][v] for v in range(36) if mask >> v & 1)

    def inv_verts(mask, g):
        return sum(1 << v for v in range(36) if mask >> vmaps[g][v] & 1)

    def canonicalize(active, black):
        ca, cb, bg = active, black, 0
        for g in range(1, 6):
            a = act_edges(active, g)
            b = act_verts(black, g)
            if a < ca or (a == ca and b < cb):
                ca, cb, bg = a, b, g
        return ca, cb, bg

    def pick_default(rem, vw, zero_canon0=False):
        y, best = -1, 0
        m = rem
        while m:
            lsb = m & -m
            v = lsb.bit_length() - 1
            m ^= lsb
            score = 1 if (zero_canon0 and v == 0) else vw[v] + 1
            if score > best:
                best, y = score, v
        return y

    def pick_canonical(rem, vw, g, pad_bug=False):
        rm = act_verts(rem, g)
        cw = [0] * 64
        for v in range(36):
            cw[vmaps[g][v]] = vw[v]
        if pad_bug and g != 0:
            cw[0] = 0
        yc = pick_default(rm, cw)
        return -1 if yc < 0 else inv_verts(1 << yc, g).bit_length() - 1

    active = 45053881683914752
    black_before = 1048678
    after = 3145830
    mv = 21
    live = 0
    all_empty = 0
    for i, e in enumerate(es):
        if active >> i & 1:
            live |= e
            all_empty |= e & ~black_before
    rem = all_empty ^ (1 << mv)
    vw = [0] * 36
    for i, e in enumerate(es):
        if active >> i & 1:
            r = e & ~after
            sz = r.bit_count()
            w = (1024 >> sz) if sz <= 10 else 1
            for v in range(36):
                if r >> v & 1:
                    vw[v] += w

    ca, cb, wg = canonicalize(active, after & live)
    assert (ca, cb, wg) == (1425863661178880, 201328224, 3)
    assert pick_canonical(rem, vw, wg) == 11
    assert pick_canonical(rem, vw, wg, pad_bug=True) == 23

    correct = set()
    buggy = set()
    for h in range(6):
        active_h = act_edges(active, h)
        after_h = act_verts(after, h)
        rem_h = act_verts(rem, h)
        live_h = act_verts(live, h)
        vw_h = [0] * 36
        for v in range(36):
            vw_h[vmaps[h][v]] = vw[v]
        ca_h, cb_h, wg_h = canonicalize(active_h, after_h & live_h)
        assert (ca_h, cb_h) == (ca, cb)
        correct.add(inv_verts(1 << pick_canonical(rem_h, vw_h, wg_h), h).bit_length() - 1)
        buggy.add(
            inv_verts(1 << pick_canonical(rem_h, vw_h, wg_h, pad_bug=True), h).bit_length() - 1
        )
    assert correct == {11}
    assert buggy == {11, 23}


@pytest.mark.skipif(not which("g++"), reason="native certificate test requires g++")
def test_native_solver_and_verifier_smoke(tmp_path):
    binary = tmp_path / "cert"
    run(
        [
            "g++",
            "-O2",
            "-std=c++20",
            "-Wall",
            "-Wextra",
            "-Werror",
            "-pthread",
            str(SOURCE),
            "-o",
            str(binary),
        ],
        check=True,
    )
    tiny = "0 64 1\n4 0 1 2 3\n1\n0 -1\n"
    table = tmp_path / "ov.txt"
    solved = run(
        [str(binary), "solve", "1", str(table)], input=tiny, text=True, capture_output=True, check=True
    )
    assert "SOLVE_DONE WHITE" in solved.stdout
    verified = run(
        [str(binary), "verify", "1", str(table)], input=tiny, text=True, capture_output=True, check=True
    )
    assert "ZERO_SEARCH_VERIFY_PASS" in verified.stdout

    table.write_text("1\n1 1 2\n")
    verified = run(
        [str(binary), "verify", "1", str(table)], input=tiny, text=True, capture_output=True, check=True
    )
    assert "loaded_overrides=1" in verified.stdout
    assert "ZERO_SEARCH_VERIFY_PASS" in verified.stdout
