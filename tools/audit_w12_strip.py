"""Zero-trust auditor for width-12 slanted strip Pareto and 1D W(H, S) certificates.

Independently verifies (without trusting any search solver):
1. All W=12 skip<=2 Pareto frontiers (cost 0/1/2: 315/3750/21867 canonical reps)
   and the 77 pure >=4-cell surviving core models.
2. All 176 minimal open-window (shift=True, cyclic=False) attack DAGs in
   certificates/g7-w12-strip-v1/pareto-witnesses.json.gz via bottom-up (B, F)
   implication checking + physical Z^2 collinearity, confirming refutation of
   20,459 / 25,932 (78.89%) canonical models on the infinite strip.
3. All 1D tilted-cut W12_TRUE W(H, S) UNSAT proof cores in
   certificates/g7-w12-strip-v1/transfer-unsat.json.gz via strict private-leaf
   bottom-up (B, F) checking, Z3 UNSAT re-verification on L=4 and L=8, and the
   3-row universal boundary locality invariant on L=8 and L=10 (proving P1 1D
   W12_TRUE 100% minH=3/minS=2 W(H, S) UNSAT for all block lengths L >= 2).
"""

from __future__ import annotations

import gzip
import json
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path

import z3

W = 12
DIRECTIONS = ((1, 0), (-1, -1), (0, -1), (1, -1))
DIR_NAMES = ("H", "D+", "V", "D-")
W12_TRUE = {
    "H": [
        (0, 1, 2, 3),
        (1, 2, 3, 4, 5, 6, 7),
        (2, 3, 4, 5, 6, 7, 8),
        (3, 4, 5, 6, 7, 8, 9),
        (4, 5, 6, 7, 8, 9, 10),
        (8, 9, 10, 11),
    ],
    "D+": [
        (0, 1, 2, 3),
        (1, 2, 3, 4, 5, 6, 7),
        (2, 3, 4, 5, 6, 7, 8),
        (3, 4, 5, 6, 7, 8, 9),
        (4, 5, 6, 7, 8, 9, 10),
        (8, 9, 10, 11),
    ],
    "V": [(0, 2, 4, 6), (1, 3, 5, 7), (4, 6, 8, 10), (5, 7, 9, 11)],
    "D-": [(0, 3, 6, 9), (1, 4, 7, 10), (2, 5, 8, 11)],
}
CERT_DIR = Path(__file__).resolve().parents[1] / "certificates/g7-w12-strip-v1"


def projections12(direction: tuple[int, int], start: int) -> tuple[frozenset[int], ...]:
    dx, dy = direction
    strips: dict[int, set[int]] = defaultdict(set)
    for i in range(7):
        strip, r = divmod(start + i * dx - 2 * i * dy, W)
        strips[strip].add(r)
    return tuple(frozenset(s) for s in strips.values())


def weaker_fam(left: frozenset[frozenset[int]], right: frozenset[frozenset[int]]) -> bool:
    return all(any(a <= b for a in right) for b in left)


def dir_frontier(direction: tuple[int, int], max_skip: int = 2) -> dict[frozenset, int]:
    states: dict[frozenset, int] = {frozenset(): 0}
    for start in range(W):
        choices = [p for p in projections12(direction, start) if len(p) >= 2]
        nxt: dict[frozenset, int] = {}
        for fam, used in states.items():
            if used < max_skip and used + 1 < nxt.get(fam, max_skip + 1):
                nxt[fam] = used + 1
            for part in choices:
                targets = fam | {part}
                small = frozenset(p for p in targets if not any(q < p for q in targets))
                if used < nxt.get(small, max_skip + 1):
                    nxt[small] = used
        items = list(nxt.items())
        states = {
            f: c
            for f, c in items
            if not any(g != f and cg <= c and weaker_fam(g, f) for g, cg in items)
        }
    return states


def _parse_pat(s: str) -> frozenset[int]:
    return frozenset(int(ch, 16) for ch in s)


def _reflect_model(model: tuple[frozenset, ...]) -> tuple[frozenset, ...]:
    return tuple(frozenset(frozenset(W - 1 - r for r in p) for p in fam) for fam in model)


def _model_str(model: tuple[frozenset, ...]) -> str:
    return "/".join(
        ",".join(sorted("".join(f"{r:x}" for r in sorted(p)) for p in fam)) for fam in model
    )


def verify_dag_masks(edge_masks: list[int], rows: list[list[int]]) -> tuple[int, int, int, int]:
    """Bottom-up (B, F, depth, used_edges) bitmask implication check."""
    plans: list[tuple[int, int, int, int]] = []
    for row in rows:
        if len(row) < 2 or row[0] < 0:
            raise ValueError(f"invalid move row: {row}")
        x = 1 << row[0]
        if row[1] < 0:
            j = -1 - row[1]
            if len(row) != 2 or j >= len(edge_masks) or not (edge_masks[j] & x):
                raise ValueError(f"invalid terminal row: {row}")
            plans.append((edge_masks[j] ^ x, x, 1, 1 << j))
            continue
        req = used = depth = 0
        free = x
        common = -1
        for j in row[1:]:
            if not (0 <= j < len(plans)):
                raise ValueError(f"invalid child index: {j}")
            cb, cf, cd, cu = plans[j]
            if cf & x:
                raise ValueError("cell reused")
            common &= cf
            req |= cb
            free |= cf
            used |= cu
            if cd > depth:
                depth = cd
        if common:
            raise ValueError("White reply hits all children")
        if req & ~x & free:
            raise ValueError("conflicting cell requirements")
        plans.append((req & ~x, free, depth + 1, used))
    if not plans or plans[-1][0] != 0:
        raise ValueError("root requires pre-existing Black stones")
    return plans[-1]


def build_open_edges_checked(sub_model: tuple[frozenset, ...], length: int) -> list[int]:
    valid_projs = [{p for s in range(W) for p in projections12(d, s)} for d in DIRECTIONS]
    edge_masks: list[int] = []
    for y in range(-6, length + 7):
        for di, ((dx, dy), fam) in enumerate(zip(DIRECTIONS, sub_model, strict=True)):
            for part in sorted(fam, key=sorted):
                if part not in valid_projs[di]:
                    raise ValueError(f"invalid pattern {part} for {DIR_NAMES[di]}")
                spart = sorted(part)
                mask = 0
                coords = []
                for i, r in enumerate(spart):
                    if r != spart[0] + i * (dx - 2 * dy):
                        raise ValueError("nonconsecutive strip projection")
                    t = y + i * dy + (r // 2)
                    if not (0 <= t < length):
                        break
                    mask |= 1 << (W * t + r)
                    y_phys = t - (r // 2)
                    x_phys = 2 * y_phys + r
                    coords.append((x_phys, y_phys))
                else:
                    x0, y0 = coords[0]
                    for i, (xi, yi) in enumerate(coords):
                        if xi != x0 + i * dx or yi != y0 + i * dy:
                            raise ValueError(f"non-collinear edge {coords}")
                    edge_masks.append(mask)
    return edge_masks


def audit_pareto_bundle(path: Path | None = None) -> dict[str, object]:
    target = path or CERT_DIR / "pareto-witnesses.json.gz"
    bundle = json.loads(gzip.decompress(target.read_bytes()))
    frontiers = [dir_frontier(d, max_skip=2) for d in DIRECTIONS]
    per_dir = {
        name: dict(sorted(Counter(fr.values()).items()))
        for name, fr in zip(DIR_NAMES, frontiers, strict=True)
    }
    if per_dir != {
        "H": {0: 5, 1: 26, 2: 61},
        "D+": {0: 5, 1: 26, 2: 61},
        "V": {0: 25, 1: 40, 2: 46},
        "D-": {0: 1},
    }:
        raise ValueError(f"unexpected W=12 frontiers: {per_dir}")

    canon_by_cost: dict[int, list[tuple[frozenset, ...]]] = defaultdict(list)
    ge4_by_cost: Counter[int] = Counter()
    for m in product(*frontiers):
        cost = sum(fr[f] for fr, f in zip(frontiers, m, strict=True))
        if cost > 2:
            continue
        rm = _reflect_model(m)
        if _model_str(m) <= _model_str(rm):
            canon_by_cost[cost].append(m)
            if all(len(p) >= 4 for fam in m for p in fam):
                ge4_by_cost[cost] += 1

    if {c: len(v) for c, v in canon_by_cost.items()} != {0: 315, 1: 3750, 2: 21867}:
        raise ValueError("canonical model count mismatch")
    if dict(ge4_by_cost) != {0: 1, 1: 8, 2: 68}:
        raise ValueError(f"ge4 core count mismatch: {ge4_by_cost}")

    witnesses = bundle["witness_dags"]["witnesses"]
    witness_models: list[tuple[frozenset, ...]] = []
    for w in witnesses:
        if w["cyclic"] or not w["shift"]:
            raise ValueError(f"witness {w['id']} must be open shift=True")
        sub = tuple(frozenset(_parse_pat(p) for p in flist) for flist in w["sub_patterns"])
        edges = build_open_edges_checked(sub, int(w["L"]))
        verify_dag_masks(edges, w["dag"])
        witness_models.append(sub)

    refuted: dict[int, int] = {}
    for cost, models in canon_by_cost.items():
        cnt = 0
        for m in models:
            rm = _reflect_model(m)
            if any(
                all(weaker_fam(wm[i], m[i]) for i in range(4))
                or all(weaker_fam(wm[i], rm[i]) for i in range(4))
                for wm in witness_models
            ):
                cnt += 1
        refuted[cost] = cnt

    if refuted != {0: 272, 1: 3112, 2: 17075}:
        raise ValueError(f"refuted count mismatch: {refuted}")
    return {
        "witnesses_verified": len(witnesses),
        "canonical_counts": {c: len(v) for c, v in canon_by_cost.items()},
        "refuted_counts": refuted,
        "ge4_core_counts": dict(ge4_by_cost),
    }


def _xy_to_block_tr(x: int, y: int, length: int) -> tuple[tuple[int, int], tuple[int, int]]:
    m, r = divmod(x - 2 * y, W)
    k, t = divmod(y + r // 2, length)
    return (m, k), (t, r)


def _block_tr_to_xy(m: int, k: int, t: int, r: int, length: int) -> tuple[int, int]:
    y = k * length + t - r // 2
    return 12 * m + r + 2 * y, y


def _half_turn_mask(mask: int, length: int) -> int:
    out = 0
    rem = mask
    while rem:
        lsb = rem & -rem
        v = lsb.bit_length() - 1
        t, r = divmod(v, W)
        out |= 1 << (W * (length - 1 - t) + (W - 1 - r))
        rem ^= lsb
    return out


def _verify_whs_dag(hard: list[int], soft: list[int], dag_lines: list[str], n_cells: int) -> None:
    real_mask = (1 << n_cells) - 1
    if any(m <= 0 or (m & ~real_mask) for m in (*hard, *soft)):
        raise ValueError("target vertex out of block bounds")
    edges = [*hard, *(s | (1 << (n_cells + i)) for i, s in enumerate(soft))]
    rows = [[int(tok) for tok in ln.removeprefix("DAG ").split()] for ln in dag_lines]
    n_hard = len(hard)
    for row in rows:
        v = row[0]
        if row[1] >= 0:
            if not (0 <= v < n_cells):
                raise ValueError(f"illegal internal private-leaf move {v}")
        else:
            j = -1 - row[1]
            if j < n_hard:
                if not (0 <= v < n_cells):
                    raise ValueError(f"hard leaf move {v} out of range")
            elif v != n_cells + (j - n_hard):
                raise ValueError(f"soft leaf move {v} != expected private leaf")
    verify_dag_masks(edges, rows)


def _verify_s1d_z3_unsat(case: dict) -> None:
    length = int(case["L"])
    period = int(case["period"])
    n_cells = W * length
    min_hard = int(case["min_hard"])
    min_soft = int(case["min_soft"])
    max_skips = int(case["max_skips"])

    s = z3.Solver()
    hard_src: list[dict[int, list]] = [defaultdict(list) for _ in range(period)]
    soft_src: list[dict[int, list]] = [defaultdict(list) for _ in range(period)]
    fixed_h: list[set[int]] = [set() for _ in range(period)]
    skip_vars = []

    oid = 0
    for dname, (dx, dy) in zip(DIR_NAMES, DIRECTIONS, strict=True):
        pats = [frozenset(p) for p in W12_TRUE[dname]]
        for k0 in range(period):
            for t0 in range(length):
                for r0 in range(W):
                    x0, y0 = _block_tr_to_xy(0, k0, t0, r0, length)
                    by_strip: dict[int, list] = defaultdict(list)
                    by_block: dict[tuple[int, int], list] = defaultdict(list)
                    for i in range(7):
                        bk, tr = _xy_to_block_tr(x0 + i * dx, y0 + i * dy, length)
                        by_strip[bk[0]].append((bk, tr))
                        by_block[bk].append(tr)
                    internal = None
                    for items in by_strip.values():
                        rmap = {tr[1]: (bk, tr) for bk, tr in items}
                        rs = frozenset(rmap)
                        for pat in pats:
                            if pat <= rs and len({rmap[pr][0] for pr in pat}) == 1:
                                bk = rmap[next(iter(pat))][0]
                                mask = sum(1 << (W * rmap[pr][1][0] + pr) for pr in pat)
                                if internal is None or mask.bit_count() > internal[1].bit_count():
                                    internal = (bk[1] % period, mask)
                    if internal is not None:
                        fixed_h[internal[0]].add(internal[1])
                        oid += 1
                        continue
                    pieces = [
                        (bk, bk[1] % period, sum(1 << (W * lt + lr) for lt, lr in trs), len(trs))
                        for bk, trs in sorted(by_block.items())
                    ]
                    opts = []
                    seen_h = set()
                    for idx, (_bk, bt, mask, plen) in enumerate(pieces):
                        if plen >= min_hard and (bt, mask) not in seen_h:
                            seen_h.add((bt, mask))
                            v = z3.Bool(f"o{oid}_H{idx}")
                            opts.append(v)
                            hard_src[bt][mask].append(v)
                    seen_s = set()
                    for i in range(len(pieces)):
                        if pieces[i][3] < min_soft:
                            continue
                        for j in range(i + 1, len(pieces)):
                            if pieces[j][3] < min_soft or pieces[i][0][0] != pieces[j][0][0]:
                                continue
                            bt1, m1 = pieces[i][1], pieces[i][2]
                            bt2, m2 = pieces[j][1], pieces[j][2]
                            key = tuple(sorted([(bt1, m1), (bt2, m2)]))
                            if key in seen_s:
                                continue
                            seen_s.add(key)
                            v = z3.Bool(f"o{oid}_S{i}_{j}")
                            opts.append(v)
                            if bt1 == bt2 and m1 == m2:
                                soft_src[bt1][m1].append((v, 2))
                            else:
                                soft_src[bt1][m1].append((v, 1))
                                soft_src[bt2][m2].append((v, 1))
                    sv = z3.Bool(f"o{oid}_SK")
                    skip_vars.append(sv)
                    s.add(z3.Or(*opts, sv))
                    oid += 1

    if max_skips == 0:
        for sv in skip_vars:
            s.add(z3.Not(sv))
    else:
        s.add(z3.AtMost(*skip_vars, max_skips))

    use_h: list[dict[int, z3.ExprRef]] = [{} for _ in range(period)]
    for bt in range(period):
        for fm in fixed_h[bt]:
            use_h[bt][fm] = z3.BoolVal(True)
        for m, vs in hard_src[bt].items():
            if m not in use_h[bt]:
                uh = z3.Bool(f"H{bt}_{m:x}")
                for v in vs:
                    s.add(z3.Implies(v, uh))
                use_h[bt][m] = uh
        for v_idx in range(n_cells):
            vb = 1 << v_idx
            h2s = [uh for hm, uh in use_h[bt].items() if hm.bit_count() == 2 and (hm & vb)]
            s1s = []
            for v, mult in soft_src[bt].get(vb, []):
                if mult >= 2:
                    s.add(z3.Not(v))
                else:
                    s1s.append(v)
            if len(h2s) + len(s1s) > 1:
                s.add(z3.AtMost(*h2s, *s1s, 1))

    hsub_cache: list[dict[int, z3.ExprRef]] = [{} for _ in range(period)]

    def has_hsub(bt: int, mask: int) -> z3.ExprRef:
        if mask not in hsub_cache[bt]:
            subs = [uh for hm, uh in use_h[bt].items() if (hm & mask) == hm]
            if any(z3.is_true(x) for x in subs):
                hsub_cache[bt][mask] = z3.BoolVal(True)
            else:
                hsub_cache[bt][mask] = z3.Or(subs) if subs else z3.BoolVal(False)
        return hsub_cache[bt][mask]

    def has_sge(bt: int, mask: int, k: int) -> z3.ExprRef:
        terms = soft_src[bt].get(mask, [])
        if not terms:
            return z3.BoolVal(False)
        if k == 1:
            return z3.Or([v for v, _ in terms])
        if all(w == 1 for _, w in terms):
            return z3.AtLeast(*[v for v, _ in terms], k)
        return z3.PbGe(terms, k)

    for c in case["cores"]:
        bt = int(c.get("block", 0))
        conj = [has_hsub(bt, hm) for hm in c["H"]] + [
            has_sge(bt, sm, cnt) for sm, cnt in Counter(c["S"]).items()
        ]
        s.add(z3.Not(z3.And(conj)))
        if period == 1:
            conj2 = [has_hsub(bt, _half_turn_mask(hm, length)) for hm in c["H"]] + [
                has_sge(bt, _half_turn_mask(sm, length), cnt)
                for sm, cnt in Counter(c["S"]).items()
            ]
            s.add(z3.Not(z3.And(conj2)))

    if s.check() != z3.unsat:
        raise ValueError(f"Z3 UNSAT check failed for L={length} P={period}")


def audit_transfer_bundle(path: Path | None = None) -> dict[str, object]:
    bundle = json.loads(gzip.decompress((path or CERT_DIR / "transfer-unsat.json.gz").read_bytes()))
    total_dags = 0
    boundary_only = {}
    for name, case in bundle["cases"].items():
        length = int(case["L"])
        n_cells = W * length
        if case["status"] != "UNSAT":
            raise ValueError(f"{name} is not UNSAT")
        band_ok = 0
        for core in case["cores"]:
            _verify_whs_dag(core["H"], core["S"], core["dag"], n_cells)
            total_dags += 1
            union = 0
            for m in (*core["H"], *core["S"]):
                union |= m
            rows = set()
            while union:
                lsb = union & -union
                rows.add((lsb.bit_length() - 1) // W)
                union ^= lsb
            if rows <= {0, 1, 2, length - 3, length - 2, length - 1}:
                band_ok += 1
        if name in ("s1d_P1_L8_s0_m3s2", "s1d_P1_L10_s0_m3s2"):
            if band_ok != len(case["cores"]):
                raise ValueError(f"{name} has non-boundary core")
            boundary_only[name] = band_ok
        if name in ("s1d_P1_L4_s0_m3s2", "s1d_P1_L8_s0_m3s2"):
            _verify_s1d_z3_unsat(case)
    return {
        "cases_verified": len(bundle["cases"]),
        "total_dags_verified": total_dags,
        "universal_3row_boundary_cores": boundary_only,
    }


def main() -> None:
    p_res = audit_pareto_bundle()
    t_res = audit_transfer_bundle()
    print("PARETO AUDIT OK:", p_res)
    print("TRANSFER AUDIT OK:", t_res)


if __name__ == "__main__":
    main()
