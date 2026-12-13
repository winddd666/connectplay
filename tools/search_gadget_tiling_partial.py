"""Bounded search for improved partial coverage using freely placed safe gadgets."""

import argparse
import gzip
import hashlib
import json
from pathlib import Path
from time import monotonic

import z3

from search_gadget_tiling import CORE, CORE_SHA, CELLS, DIRECTIONS, candidates, write
from connectplay.block_grouped import verify_defense


def solve_partial(options, width, height, directions, threshold, seconds):
    variables = [z3.Bool(f'tile_{i}') for i in range(len(options))]
    cell_rows = [[] for _ in range(width * height)]
    line_rows = [[] for _ in range(width * height * len(directions))]
    for i, option in enumerate(options):
        for cell in option['cell_ids']:
            cell_rows[cell].append((variables[i], 1))
        for line in option['line_ids']:
            line_rows[line].append(variables[i])
    solver = z3.Solver()
    solver.set(timeout=int(seconds * 1000), random_seed=17)
    solver.add([z3.PbEq(row, 1) if row else z3.BoolVal(False) for row in cell_rows])
    solver.add(z3.PbGe([(z3.Or(row), 1) for row in line_rows], threshold))
    verdict = solver.check()
    selection = None
    if verdict == z3.sat:
        model = solver.model()
        selection = [i for i, v in enumerate(variables) if z3.is_true(model.eval(v, model_completion=True))]
    return str(verdict), selection, solver


def independent_coverage(options, selection, targets, width, height, k, directions):
    owners = {}
    for index in selection:
        for label, (x, y) in enumerate(options[index]['cells']):
            key = x % width, y % height
            if key in owners:
                raise ValueError('tile ownership is not disjoint')
            owners[key] = index, label, x, y
    if len(owners) != width * height:
        raise ValueError('not all physical cells have an owner')
    covered, uncovered = [], []
    for y in range(height):
        for x in range(width):
            for di in directions:
                dx, dy = DIRECTIONS[di]
                local = {}
                for t in range(k):
                    px, py = x + t * dx, y + t * dy
                    index, label, gx, gy = owners[(px % width, py % height)]
                    assert (px - gx) % width == 0 and (py - gy) % height == 0
                    key = index, (px - gx) // width, (py - gy) // height
                    local[key] = local.get(key, 0) | 1 << label
                support = next(((tile, target) for tile, mask in local.items() for target in targets
                                if mask & target == target), None)
                if support is None:
                    uncovered.append([x, y, di])
                else:
                    covered.append({'line': [x, y, di], 'tile': support[0], 'target': support[1]})
    return covered, uncovered


def exhaustive_maximum(options, width, height):
    full = (1 << (width * height)) - 1
    pairs = [(sum(1 << i for i in o['cell_ids']), sum(1 << i for i in o['line_ids'])) for o in options]
    def visit(cells, lines):
        if cells == full:
            return lines.bit_count()
        first = (full ^ cells) & -(full ^ cells)
        return max((visit(cells | cm, lines | lm) for cm, lm in pairs if cm & first and not cm & cells), default=-1)
    return visit(0, 0)


def main():
    if not __debug__:
        raise RuntimeError('proof checks require normal Python without -O or PYTHONOPTIMIZE')
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument('--output', type=Path, required=True)
    parser.add_argument('--period', type=int, nargs=2)
    parser.add_argument('--seconds', type=float, default=10)
    parser.add_argument('--controls', action='store_true')
    args = parser.parse_args()
    if not 0 < args.seconds <= 15:
        raise ValueError('bounded solver time required')
    args.output.mkdir(parents=True)
    started = monotonic()
    if args.controls:
        rows = []
        for k, expected in [(2, 4), (3, 8)]:
            options, _ = candidates([(0, 0), (1, 0)], [3], 4, 2, k, [0])
            maximum = exhaustive_maximum(options, 4, 2)
            assert maximum == expected
            for threshold in [maximum, maximum + 1]:
                verdict, selection, _ = solve_partial(options, 4, 2, [0], threshold, 3)
                assert verdict == ('sat' if threshold == maximum else 'unsat')
                if selection is not None:
                    actual, _ = independent_coverage(options, selection, [3], 4, 2, k, [0])
                    assert len(actual) == maximum
                rows.append({'k': k, 'threshold': threshold, 'exhaustive_maximum': maximum, 'status': verdict})
        write(args.output / 'controls.json', {'verified': True, 'cases': rows})
        print(json.dumps(rows), flush=True)
        return
    width, height = args.period
    if min(width, height) < 12 or max(width, height) > 24 or width * height % 12:
        raise ValueError('outside this declared bounded period scope')
    raw = CORE.read_bytes()
    if hashlib.sha256(raw).hexdigest() != CORE_SHA:
        raise ValueError('core source changed')
    core = json.loads(gzip.decompress(raw))
    assert verify_defense(12, core) == 652
    options, orientations = candidates(CELLS, core['targets'], width, height, 7, list(range(4)))
    threshold = 11 * (4 * width * height) // 12 + 1
    write(args.output / 'input.json.gz', {'period': [width, height], 'k': 7, 'threshold': threshold,
          'core_sha256': CORE_SHA, 'core_certificate': core, 'core_cells': CELLS,
          'orientations': orientations, 'candidates': options})
    verdict, selection, solver = solve_partial(options, width, height, list(range(4)), threshold, args.seconds)
    actual, missing = independent_coverage(options, selection, core['targets'], width, height, 7, list(range(4))) if selection is not None else (None, None)
    if actual is not None:
        declared = {i for index in selection for i in options[index]['line_ids']}
        rebuilt = {4 * (r['line'][1] * width + r['line'][0]) + r['line'][2] for r in actual}
        assert declared == rebuilt and len(actual) >= threshold
    write(args.output / 'solver-input.smt2.gz', gzip.compress(solver.to_smt2().encode(), compresslevel=1, mtime=0))
    result = {'period': [width, height], 'status': verdict, 'selected': selection, 'threshold': threshold,
              'coverage': None if actual is None else len(actual), 'line_count': 4 * width * height,
              'partial_improvement_independently_verified': actual is not None,
              'full_positive_independently_verified': actual is not None and not missing,
              'protected_line_witnesses': actual, 'unprotected_lines': missing,
              'core_defense_states': 652, 'seconds': monotonic() - started,
              'unsat_proof_independently_replayed': False,
              'scope': 'A positive certifies only the independently enumerated protected line classes under the frozen even-gadget defense; unsat/unknown is not a general exclusion.'}
    write(args.output / 'result.json', result)
    print(json.dumps({k: v for k, v in result.items() if k not in ['selected', 'protected_line_witnesses', 'unprotected_lines']}), flush=True)


if __name__ == '__main__':
    main()
