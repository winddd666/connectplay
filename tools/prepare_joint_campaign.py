"""Freeze connected periodic joint geometries and independently checked baselines."""

import argparse
import gzip
import hashlib
import json
from dataclasses import asdict
from pathlib import Path
from random import Random

from connectplay.block_coverage import verify_partial
from connectplay.block_grouped import GroupedTiling, audit_geometry, compose_base_defenses
from connectplay.block_search import BandTiling
from connectplay.joint_defense import baseline_report


def adjacent(base, left, right):
    cells = {base.unlocate(left, index) for index in range(base.size)}
    return any((x + dx, y + dy) in cells
               for index in range(base.size)
               for x, y in [base.unlocate(right, index)]
               for dx, dy in ((1, 0), (-1, 0), (0, 1), (0, -1)))


def canonical_groups(groups, columns, bands):
    result = []
    for a, b in groups:
        if (a[0] % columns, a[1] % bands) > (b[0] % columns, b[1] % bands):
            a, b = b, a
        dx, dy = a[0] // columns * columns, a[1] // bands * bands
        result.append(((a[0] - dx, a[1] - dy), (b[0] - dx, b[1] - dy)))
    return tuple(sorted(result))


def random_groups(base, columns, bands, seed):
    """Sample a matching of the actual adjacency graph on periodic block residues."""
    rng = Random(seed)
    vertices = [(x, y) for x in range(columns) for y in range(bands)]
    graph = {}
    for x, y in vertices:
        graph[x, y] = [(x + dx, y + dy) for dx in range(-2, 3) for dy in range(-1, 2)
                       if ((x + dx) % columns, (y + dy) % bands) != (x, y)
                       and adjacent(base, (x, y), (x + dx, y + dy))]

    def match(available):
        if not available:
            return []
        options = {u: [v for v in graph[u] if (v[0] % columns, v[1] % bands) in available]
                   for u in available}
        order = sorted(available)
        rng.shuffle(order)
        u = min(order, key=lambda vertex: len(options[vertex]))
        rng.shuffle(options[u])
        for v in options[u]:
            tail = match(available - {u, (v[0] % columns, v[1] % bands)})
            if tail is not None:
                return [(u, v), *tail]
        return None

    result = match(set(vertices))
    if result is None:
        raise ValueError("periodic adjacency graph has no perfect matching")
    return canonical_groups(result, columns, bands)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=20260905)
    parser.add_argument("--random-per-period", type=int, default=3)
    args = parser.parse_args()
    if args.output.exists() or args.random_per_period < 0:
        parser.error("need a new output directory and nonnegative geometry count")
    args.output.mkdir(parents=True)
    root = Path(__file__).resolve().parents[1]
    old_cases = json.loads((root / "certificates/defense-joint-v1/cases.json").read_text())[:6]
    frozen, parents, rejected = [], [], []
    for phase in range(4):
        parent_path = root / (
            f"certificates/defense-partial-v1/remote/results/cross-p1-phase{phase}/result.json.gz")
        raw_parent = parent_path.read_bytes()
        parent = json.loads(gzip.decompress(raw_parent))
        inherited = {key: parent[key]
                     for key in ("schema", "tiling", "k", "certificates", "coverage")}
        verify_partial(inherited)
        base = BandTiling.from_dict(parent["tiling"])
        geometries = []
        seen = set()
        for old in old_cases:
            previous = GroupedTiling.from_dict(old["tiling"])
            tiling = GroupedTiling(base, previous.columns, previous.bands, previous.groups)
            if not all(adjacent(base, a, b) for a, b in tiling.groups):
                rejected.append({"old_name": old["name"], "phase": phase,
                                 "reason": "translated pattern is not edge-connected"})
                continue
            geometries.append((old["name"].rsplit("-phase", 1)[0], tiling, None))
            seen.add((tiling.columns, tiling.bands,
                      canonical_groups(tiling.groups, tiling.columns, tiling.bands)))
        replacements = 6 - len(geometries)
        for columns, bands in ((4, 2), (4, 4)):
            requested = args.random_per_period + (replacements if bands == 2 else 0)
            found = 0
            for attempt in range(1000):
                if found == requested:
                    break
                seed = args.seed + phase * 100000 + bands * 1000 + attempt
                groups = random_groups(base, columns, bands, seed)
                key = columns, bands, groups
                if key in seen:
                    continue
                seen.add(key)
                tiling = GroupedTiling(base, columns, bands, groups)
                geometries.append((f"matching-{columns}x{bands}-{found}", tiling, seed))
                found += 1
            if found != requested:
                raise ValueError("insufficient distinct registered matchings")
        for stem, tiling, seed in geometries:
            name = f"{stem}-phase{phase}"
            geometry = audit_geometry(tiling)
            if not all(geometry["edge_connected"]):
                raise ValueError("disconnected joint unit")
            certificates = compose_base_defenses(tiling, parent["certificates"])
            result = baseline_report(tiling, 7, certificates)
            result.update(name=name, geometry=geometry, parent_sha256=hashlib.sha256(
                raw_parent).hexdigest(), generator_seed=seed)
            raw = gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0)
            directory = args.output / name
            directory.mkdir()
            path = directory / "result.json.gz"
            path.write_bytes(raw)
            verify_partial(json.loads(gzip.decompress(raw)))
            parents.append({"name": name, "parent": str(path)})
            frozen.append({"name": name, "tiling": asdict(tiling), "generator_seed": seed,
                           "covered": result["coverage"]["covered"],
                           "total": result["coverage"]["total"], "kinds": tiling.kind_count,
                           "sha256": hashlib.sha256(raw).hexdigest(),
                           "parent": str(parent_path.relative_to(root)),
                           "parent_sha256": result["parent_sha256"]})
            print(json.dumps({"name": name, "kinds": tiling.kind_count,
                              "covered": result["coverage"]["covered"],
                              "total": result["coverage"]["total"]}), flush=True)
    (args.output / "parents.json").write_text(json.dumps(parents, indent=2) + "\n")
    (args.output / "geometries.json").write_text(json.dumps(frozen, indent=2) + "\n")
    (args.output / "rejected-patterns.json").write_text(json.dumps(rejected, indent=2) + "\n")


if __name__ == "__main__":
    main()
