"""Bounded periodic packing proposals for a fully verified twelve-cell gadget."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import monotonic

import z3

from connectplay.block_grouped import verify_defense
from connectplay.policy_capacity import physical_line_catalog
from check_policy_capacity_audit import protected_lines

ROOT = Path(__file__).resolve().parents[1]
CORE = ROOT / "certificates/defense-pricing-components-v1/source-96/component-00/certificate.json.gz"
CORE_SHA = "e23d60d814a521e5d5e63dfd5f1eae74fd2794c8121f2bbc185ca0ae7eb9ce37"
CELLS = [(x + y, y) for y in range(3) for x in range(4)]
TRANSFORMS = [(1, 0, 0, 1), (0, -1, 1, 0), (-1, 0, 0, -1), (0, 1, -1, 0),
              (-1, 0, 0, 1), (1, 0, 0, -1), (0, 1, 1, 0), (0, -1, -1, 0)]
DIRECTIONS = [(1, 0), (0, 1), (1, 1), (1, -1)]


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def write(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2) + "\n").encode()
    if path.suffix == ".gz" and not isinstance(value, bytes):
        raw = gzip.compress(raw, compresslevel=1, mtime=0)
    with path.open("xb") as stream:
        stream.write(raw)


def candidates(cells, targets, width, height, k, directions):
    result, seen, orientations = [], set(), []
    for orientation, (a, b, c, d) in enumerate(TRANSFORMS):
        points = [(a * x + b * y, c * x + d * y) for x, y in cells]
        xmin, ymin = min(x for x, _ in points), min(y for _, y in points)
        points = [(x - xmin, y - ymin) for x, y in points]
        primary = {(r['start'][0], r['start'][1], r['direction_index'])
                   for r in physical_line_catalog(points, k)
                   if any(t & r['intersection_mask'] == t for t in targets)}
        independent = protected_lines(points, targets, k)
        if primary != independent:
            raise ValueError('actual protected line sets differ')
        actual = sorted((x, y, directions.index(di)) for x, y, di in primary if di in directions)
        orientations.append({'orientation': orientation, 'cells': points, 'actual_lines': actual})
        for y in range(height):
            for x in range(width):
                lifted = [(u + x, v + y) for u, v in points]
                cell_ids = [v % height * width + u % width for u, v in lifted]
                if len(set(cell_ids)) != len(cells):
                    continue
                line_ids = sorted({len(directions) * ((v + y) % height * width + (u + x) % width) + di
                                   for u, v, di in actual})
                cell_mask = sum(1 << i for i in cell_ids)
                line_mask = sum(1 << i for i in line_ids)
                key = cell_mask, line_mask
                if key in seen:
                    continue
                seen.add(key)
                result.append({'orientation': orientation, 'translation': [x, y], 'cells': lifted,
                               'cell_ids': cell_ids, 'line_ids': line_ids})
    return result, orientations


def verify_selection(options, selection, targets, width, height, k, directions):
    """Locate each actual point's translated owner, independently of coverage masks."""
    owners = {}
    for index in selection:
        for label, (x, y) in enumerate(options[index]['cells']):
            residue = x % width, y % height
            if residue in owners:
                raise ValueError('selected tiles overlap modulo the period')
            owners[residue] = index, label, x, y
    if len(owners) != width * height:
        raise ValueError('selected tiles leave unowned cells')
    witnesses = []
    for y in range(height):
        for x in range(width):
            for direction in directions:
                dx, dy = DIRECTIONS[direction]
                intersections = {}
                for step in range(k):
                    u, v = x + step * dx, y + step * dy
                    index, label, xx, yy = owners[(u % width, v % height)]
                    assert (u - xx) % width == 0 and (v - yy) % height == 0
                    tile = index, (u - xx) // width, (v - yy) // height
                    intersections[tile] = intersections.get(tile, 0) | 1 << label
                support = next(((tile, target) for tile, mask in intersections.items()
                                for target in targets if target & mask == target), None)
                if support is None:
                    raise ValueError('a real crossing-period winning line is unprotected')
                witnesses.append({'line': [x, y, direction], 'tile': support[0], 'target': support[1]})
    return witnesses


def solve(options, width, height, directions, seconds):
    variables = [z3.Bool(f'tile_{i}') for i in range(len(options))]
    cell_rows = [[] for _ in range(width * height)]
    line_rows = [[] for _ in range(width * height * len(directions))]
    for i, option in enumerate(options):
        for cell in option['cell_ids']:
            cell_rows[cell].append((variables[i], 1))
        for line in option['line_ids']:
            line_rows[line].append(variables[i])
    solver = z3.Solver()
    solver.set(timeout=int(seconds * 1000), random_seed=7)
    solver.add([z3.PbEq(row, 1) if row else z3.BoolVal(False) for row in cell_rows])
    solver.add([z3.Or(row) for row in line_rows])
    verdict = solver.check()
    selected = [i for i, v in enumerate(variables) if z3.is_true(solver.model().eval(v, model_completion=True))] if verdict == z3.sat else None
    return str(verdict), selected, solver


def exhaustive_small(options, width, height, directions):
    full_cells, full_lines = (1 << (width * height)) - 1, (1 << (width * height * len(directions))) - 1
    masks = [(sum(1 << i for i in o['cell_ids']), sum(1 << i for i in o['line_ids'])) for o in options]
    def visit(cells, lines):
        if cells == full_cells:
            return lines == full_lines
        first = (full_cells ^ cells) & -(full_cells ^ cells)
        return any(visit(cells | cm, lines | lm) for cm, lm in masks if cm & first and not cm & cells)
    return visit(0, 0)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--period', type=int, nargs=2)
    parser.add_argument('--seconds', type=float, default=10)
    parser.add_argument('--controls', action='store_true')
    args = parser.parse_args()
    if not 0 < args.seconds <= 30:
        parser.error('small positive bounded solver time required')
    args.output.mkdir(parents=True)
    started = monotonic()
    if args.controls:
        results = []
        for k in [2, 3]:
            options, _ = candidates([(0, 0), (1, 0)], [3], 4, 2, k, [0])
            exhaustive = exhaustive_small(options, 4, 2, [0])
            verdict, selected, _ = solve(options, 4, 2, [0], args.seconds)
            assert exhaustive == (k == 3) and verdict == ('sat' if exhaustive else 'unsat')
            if selected is not None:
                verify_selection(options, selected, [3], 4, 2, k, [0])
            results.append({'k': k, 'solver': verdict, 'independent_exhaustive': exhaustive})
        write(args.output / 'controls.json', {'verified': True, 'cases': results})
        print(json.dumps(results), flush=True)
        return
    width, height = args.period
    if min(width, height) < 12 or max(width, height) > 36 or width * height % 12:
        raise ValueError('declared period must hold distinct real gadget labels')
    raw = CORE.read_bytes()
    if sha(raw) != CORE_SHA:
        raise ValueError('frozen core proof changed')
    certificate = json.loads(gzip.decompress(raw))
    if verify_defense(12, certificate) != 652:
        raise ValueError('complete small defense replay failed')
    options, orientations = candidates(CELLS, certificate['targets'], width, height, 7, list(range(4)))
    assert all(len(o['actual_lines']) == 48 for o in orientations)
    assert all(len(o['line_ids']) == 48 for o in options)
    write(args.output / 'input.json.gz', {'period': [width, height], 'k': 7, 'core_sha256': CORE_SHA,
          'core_cells': CELLS, 'core_certificate': certificate, 'orientations': orientations,
          'candidates': options, 'source_sha256': sha(Path(__file__).read_bytes())})
    verdict, selected, solver = solve(options, width, height, list(range(4)), args.seconds)
    witnesses = verify_selection(options, selected, certificate['targets'], width, height, 7, list(range(4))) if selected is not None else None
    write(args.output / 'solver-input.smt2.gz', gzip.compress(solver.to_smt2().encode(), compresslevel=1, mtime=0))
    result = {'period': [width, height], 'status': verdict, 'selected': selected,
              'full_positive_independently_verified': witnesses is not None,
              'winning_line_witnesses': witnesses, 'candidate_count': len(options),
              'seconds': monotonic() - started, 'core_defense_states': 652,
              'unsat_proof_independently_replayed': False,
              'scope': 'Only these D4 images of this twelve-cell gadget and this periodic tiling; solver unsat/unknown alone is not an accepted general exclusion.'}
    write(args.output / 'result.json', result)
    print(json.dumps({k: v for k, v in result.items() if k not in ['winning_line_witnesses', 'selected']}), flush=True)


if __name__ == '__main__':
    main()
