"""Freeze two actual geometric extended pairing LPs and their complete checks."""

import argparse
import gzip
import hashlib
import io
import json
import tarfile
from pathlib import Path

from connectplay.block_grouped import decode_tiling
from connectplay.declared_policy_release import check_release_binding, linked_release_sources
from connectplay.label_transport import line_catalog, target_family
from connectplay.policy_capacity import physical_line_catalog


def sha(raw):
    return hashlib.sha256(raw).hexdigest()


def encode(value):
    return (json.dumps(value, indent=2) + "\n").encode()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base", type=Path, required=True)
    parser.add_argument("--extra-release", type=Path, required=True)
    parser.add_argument("--remote-root", required=True)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    project = Path(__file__).resolve().parents[1]
    remote = Path(args.remote_root)
    if not remote.is_relative_to("/home/amax/xzq"):
        raise ValueError("remote root must be a new xzq child")
    files, bindings = {}, {}

    def original(path, name):
        raw = path.read_bytes()
        files[name] = raw
        bindings[name] = {"path": str(path.resolve()), "sha256": sha(raw)}
        return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

    base_matrix = json.loads((args.base / "matrix.json").read_bytes())
    library = original(
        args.base / "inputs/capacity/policy-targets.json", "inputs/original-policy-targets.json"
    )
    policies = [list(target_family(24, row["targets"])) for row in library["policies"]]
    releases = []
    for index, path in enumerate(
        [args.base / p for p in base_matrix["releases"]] + [args.extra_release]
    ):
        name = f"inputs/source-release-{index:03d}.json"
        release = original(path, name)
        linked = {}
        local = path.with_name(path.name + ".attachments")
        for suffix, source in linked_release_sources(release).items():
            source_path = local / suffix if local.is_dir() else Path(source["path"])
            raw = source_path.read_bytes()
            if sha(raw) != source["sha256"]:
                raise ValueError("release source attachment changed")
            linked[suffix] = raw
            files[name + ".attachments/" + suffix] = raw
        check_release_binding(release, linked)
        releases.append({"file": name, "sha256": sha(files[name])})
        policies.append(list(target_family(24, release["targets"])))
    verified_count = len(policies)
    extra_count = 0
    for index, name in enumerate(base_matrix["ability_supersets"]):
        value = original(args.base / name, f"inputs/source-abilities-{index:03d}.json.gz")
        policies.extend(list(target_family(24, row["targets"])) for row in value["policies"])
        extra_count += len(value["policies"])
    if verified_count != 294 or extra_count != 6688 or len(policies) != 6982:
        raise ValueError("expected exactly 293 + new 93 release + 6688 literal abilities")
    summary = original(
        args.base / "inputs/capacity/capacity-summary.json", "inputs/original-capacity-summary.json"
    )
    if summary["policy_targets_sha256"] != sha(files["inputs/original-policy-targets.json"]):
        raise ValueError("original declared library differs from its completed audit")
    cases = []
    for number in (0, 1):
        reference = next(r for r in summary["geometries"] if r["geometry_index"] == number)
        name = f"inputs/source-geometry-{number:03d}.json"
        geometry = original(args.base / "inputs/capacity" / reference["path"], name)
        if sha(files[name]) != reference["sha256"]:
            raise ValueError("original actual geometry bytes changed")
        tiling = decode_tiling(geometry["tiling"])
        width, height = tiling.period
        kinds = []
        for kind in range(tiling.kind_count):
            cells = [list(tiling.unlocate((0, 0, kind), i)) for i in range(24)]
            rows = line_catalog(cells)
            anchor = {
                (*r["start"], r["direction_index"], r["intersection_mask"])
                for r in physical_line_catalog(cells)
                if r["intersection_mask"].bit_count() >= 2
            }
            if set(rows) != anchor:
                raise ValueError("independent actual line catalogs disagree")
            cache = {
                target: sum(
                    1 << i for i, (_, _, _, mask) in enumerate(rows) if target & mask == target
                )
                for target in {t for family in policies for t in family}
            }
            signatures = []
            for family in policies:
                signature = 0
                for target in family:
                    signature |= cache[target]
                signatures.append(signature)
            kinds.append(
                {
                    "cells": cells,
                    "real_lines": [list(r[:3]) for r in rows],
                    "line_masks": [r[3] for r in rows],
                    "residues": [4 * ((y % height) * width + x % width) + d for x, y, d, _ in rows],
                    "policy_signatures": signatures,
                }
            )
        problem = {
            "schema": "connectplay-actual-static-pairing-extended-bound-v1",
            "size": 24,
            "geometry_index": number,
            "tiling": geometry["tiling"],
            "period": [width, height],
            "line_count": 4 * width * height,
            "policy_targets": policies,
            "kinds": kinds,
            "source_declared_policy_count": verified_count,
            "literal_ability_count": extra_count,
            "literal_safety_assumed_by_this_upper_bound": False,
            "all_static_disjoint_pairings_included": True,
            "original_input_bindings": bindings.copy(),
        }
        problem_name = f"inputs/problem-{number:03d}.json.gz"
        files[problem_name] = gzip.compress(encode(problem), mtime=0)
        cases.append(
            {
                "geometry_index": number,
                "path": problem_name,
                "sha256": sha(files[problem_name]),
                "policy_count": len(policies),
            }
        )
    module_names = [
        "__init__.py",
        "game.py",
        "block_search.py",
        "block_grouped.py",
        "block_residual.py",
        "block_proof_cache.py",
        "label_transport.py",
        "policy_capacity.py",
        "declared_policy_release.py",
        "static_pairing_lp.py",
        "static_pairing_lp_highs.py",
    ]
    names = ["src/connectplay/" + name for name in module_names]
    names += [
        "tools/" + name
        for name in (
            "run_guarded_research.py",
            "run_static_pairing_lp_batch.py",
            "solve_static_pairing_lp.py",
            "verify_static_pairing_lp.py",
            "build_static_pairing_lp_bundle.py",
        )
    ]
    names += [
        "tests/test_static_pairing_lp.py",
        "tests/test_static_pairing_lp_highs.py",
        "docs/STATIC_PAIRING_LP_RELAXATION.md",
    ]
    for name in names:
        files[name] = (project / name).read_bytes()
    # The SciPy runtime on amax77 is Python 3.11. The previously executed
    # geometry bundle changes only these two PEP 695 alias declarations.
    compatible_game = (args.base / "src/connectplay/game.py").read_bytes()
    expected_game = files["src/connectplay/game.py"].replace(
        b"type Point = tuple[int, int]", b"Point = tuple[int, int]"
    ).replace(b"type Direction = tuple[int, int]", b"Direction = tuple[int, int]")
    if compatible_game != expected_game or sha(compatible_game) != (
        "f656a0f9484ab28da1f62048f91cafb40cf84492e2b4c6d5ee3233886eb7ac67"
    ):
        raise ValueError("compatible game snapshot has changed beyond the two type aliases")
    files["src/connectplay/game.py"] = compatible_game
    files["guard.py"] = (
        project / "certificates/defense-guard-v1/source/guard_research_jobs.py"
    ).read_bytes()
    for number in (0, 1):
        for name in ("problem.json", "result.json", "verification.json"):
            path = (
                project
                / "certificates/defense-label-transport-v1/g0-weighted25-pairing-control"
                / f"kind-{number}/{name}"
            )
            files[f"inputs/positive-pairing-kind-{number}/{name}"] = path.read_bytes()
            files[str(path.relative_to(project))] = path.read_bytes()
    for name in ("junit-run03.xml", "pytest-run03.log"):
        files["acceptance/" + name] = (
            project / "certificates/defense-static-pairing-lp-v1" / name
        ).read_bytes()
    matrix = {
        "cases": cases,
        "workers": 2,
        "solver_seconds": 240,
        "case_wall_seconds": 420,
        "replay_wall_seconds": 90,
    }
    config = {
        "root": str(remote),
        "name": remote.name,
        "max_seconds": 900,
        "cpu_count": 2,
        "virtual_memory_gib": 16,
        "environment": {
            "PYTHONPATH": f"{remote}:{remote}/src:/home/amax/xzq/connectplay-round10-20260905"
        },
        "command": [
            "/home/amax/xzq/time-series/.venv/bin/python",
            str(remote / "tools/run_static_pairing_lp_batch.py"),
        ],
    }
    files["matrix.json"], files["launch-config.json"] = encode(matrix), encode(config)
    manifest = {
        "files": {
            name: {"sha256": sha(raw), "bytes": len(raw)} for name, raw in sorted(files.items())
        },
        "scope": (
            "Exact local matching duals plus all declared-policy global dual constraints; "
            "actual real-line multiplicity preserved."
        ),
    }
    files["source-manifest.json"] = encode(manifest)
    for name, raw in files.items():
        path = args.output / "source" / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(raw)
    archive = args.output / "source.tar.gz"
    with tarfile.open(archive, "x:gz", compresslevel=1) as tar:
        for name, raw in sorted(files.items()):
            item = tarfile.TarInfo(name)
            item.size, item.mode = len(raw), 0o644
            tar.addfile(item, io.BytesIO(raw))
    archive_sha = sha(archive.read_bytes())
    base_root = args.base.parent
    previous = json.loads((base_root / "prepared.json").read_bytes())
    bootstrap = (
        (base_root / "bootstrap.py")
        .read_text()
        .replace(previous["root"], str(remote))
        .replace(previous["archive_sha256"], archive_sha)
        .replace("56,57,58,59,60,61,62,63", "32,33,34,35,36,37,38,39")
        .replace("[56,57,58,59,60,61,62,63]", "[32,33,34,35,36,37,38,39]")
    )
    with (args.output / "bootstrap.py").open("x") as stream:
        stream.write(bootstrap)
    prepared = {
        "root": str(remote),
        "archive_sha256": archive_sha,
        "files": len(files),
        "archive_bytes": archive.stat().st_size,
        "matrix": matrix,
        "config": config,
        "source_manifest_sha256": sha(files["source-manifest.json"]),
    }
    with (args.output / "prepared.json").open("x") as stream:
        json.dump(prepared, stream, indent=2)
        stream.write("\n")
    print(json.dumps(prepared))


if __name__ == "__main__":
    main()
