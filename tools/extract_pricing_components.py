"""Independently solve even components of a previously proved local strategy."""

import argparse
import gzip
import hashlib
import json
import subprocess
from pathlib import Path
from time import monotonic

from connectplay.block_grouped import verify_defense
from connectplay.block_proof_cache import LOCAL_PROOF_CACHE
from connectplay.block_residual import replay_residual
from connectplay.fixed_matching_obstruction import first_reply_matching, minimal_obstruction
from connectplay.static_pairing_lp import semantic_sha256

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("name", choices=("g0k0", "g1k1", "93", "96"))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    started = monotonic()
    deadline = started + 53
    bindings = {}

    def read(path, expected=None):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError("original source identity changed")
        bindings[str(path.resolve())] = digest
        return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

    def write(path, value):
        raw = (json.dumps(value, indent=2) + "\n").encode()
        with path.open("xb") as stream:
            stream.write(gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw)

    if args.name in ("g0k0", "g1k1"):
        index = read(
            ROOT / "certificates/defense-rational-weighted-pricing-v5-release-index.json",
            "c8c4f22b39448b0d9910245ae2a8874ca30afe1f8e9975ddc80d18c600585641",
        )
        number = 0 if args.name == "g0k0" else 1
        entry = next(
            row for row in index["entries"] if row["geometry"] == number and row["kind"] == number
        )
        source_paths = {
            role: ROOT / entry[role]["path"]
            for role in ("release", "ordinary_pool", "original_verification")
        }
        release, pool, prior = [
            read(source_paths[role], entry[role]["sha256"])
            for role in ("release", "ordinary_pool", "original_verification")
        ]
        pool_path = source_paths["ordinary_pool"]
    else:
        prepared = ROOT / "certificates/defense-arbitrary-label-v1/prepared-g1-v1"
        matrix = read(
            prepared / "matrix.json",
            "9aa75538643273e348fc5dfc45acfa4af2f4a65abbe163d88426af0c77f1cfd7",
        )
        entry = matrix["sources"][0 if args.name == "93" else 2]
        release, pool, prior = [
            read(prepared / entry[role]["path"], entry[role]["sha256"])
            for role in ("release", "pool", "verification")
        ]
        pool_path = prepared / entry["pool"]["path"]
    if pool["size"] != 24 or len(pool["certificates"]) != 1:
        raise ValueError("one original complete 24-cell source proof required")
    source = pool["certificates"][0]
    if (
        semantic_sha256(source) != release["certificate_semantic_sha256"]
        or source["targets"] != release["targets"]
        or source["checked_states"] != prior["defense_states"]
        or prior != release["source_verification"]["full_report"]
        or prior["verified"] is not True
        or prior["status"] != "safe"
        or prior["result_sha256"] != pool["source_result_sha256"]
    ):
        raise ValueError("original complete source and prior replay differ")
    edges = [{v for v in range(24) if t >> v & 1} for t in source["targets"]]
    parts = []
    for edge in edges:
        related = [part for part in parts if part & edge]
        parts = [part for part in parts if not part & edge]
        parts.append(set().union(edge, *related))
    parts.sort(key=lambda part: (-len(part), min(part)))
    neutral = sorted(set(range(24)) - set().union(*parts))
    groups = []
    for part in parts:
        cells = sorted(part)
        allocated = None
        if len(cells) % 2:
            if not neutral:
                write(
                    args.output / "unknown.json",
                    {"status": "insufficient_neutral_for_this_partition", "unsafe_claimed": False},
                )
                return
            allocated = neutral.pop(0)
            cells.append(allocated)
        groups.append((cells, allocated))
    if len(neutral) % 2:
        raise ValueError("even global board left an odd unallocated neutral set")
    groups += [(neutral[i : i + 2], None) for i in range(0, len(neutral), 2)]
    native = (
        ROOT
        / "certificates/defense-local-capacity96-v1/deployment-amax77/terminal-evidence"
        / "native/local_game_residual"
    )
    native_sha = hashlib.sha256(native.read_bytes()).hexdigest()
    if native_sha != "04e2a6a7b7b2f15587117676a72c6c4e53966f84fba347ea3cbebed5dfeabc69":
        raise ValueError("known residual native changed")
    bindings[str(native.resolve())] = native_sha
    records, components = [], []
    reconstructed = []
    for index, (cells, neutral_cell) in enumerate(groups):
        folder = args.output / f"component-{index:02d}"
        folder.mkdir()
        inverse = {v: i for i, v in enumerate(cells)}
        targets = [sum(1 << inverse[v] for v in edge) for edge in edges if edge <= set(cells)]
        for target in targets:
            reconstructed.append(sum(1 << cells[i] for i in range(len(cells)) if target >> i & 1))
        request = " ".join(map(str, [len(cells), 5000000, 2, len(targets), *targets])) + "\n"
        with (folder / "native.input").open("x") as stream:
            stream.write(request)
        solve_started = monotonic()
        try:
            process = subprocess.run(
                [str(native)],
                input=request,
                text=True,
                capture_output=True,
                timeout=max(0.1, min(40, deadline - monotonic())),
                check=False,
            )
        except subprocess.TimeoutExpired:
            write(
                args.output / "unknown.json",
                {"status": "native_timeout", "component": index, "unsafe_claimed": False},
            )
            return
        with (folder / "native.stdout").open("x") as stream:
            stream.write(process.stdout)
        with (folder / "native.stderr").open("x") as stream:
            stream.write(process.stderr)
        if process.returncode:
            raise ValueError("component native process failed")
        result = json.loads(process.stdout)
        solve_seconds = monotonic() - solve_started
        if result["status"] == "unknown":
            write(
                args.output / "unknown.json",
                {"status": "state_budget", "component": index, "unsafe_claimed": False},
            )
            return
        defense = {
            "format": result["certificate_format"],
            "size": len(cells),
            "targets": targets,
            "defender": result["status"] == "safe",
            "choices": result["residual_choices"],
        }
        replay_started = monotonic()
        checked = replay_residual(len(cells), targets, defense, defense["defender"])
        replay_seconds = monotonic() - replay_started
        if not defense["defender"]:
            write(folder / "attack.json.gz", defense)
            write(
                args.output / "partition-failed.json",
                {
                    "verified_component_attack": True,
                    "component": index,
                    "global_source_invalid_claimed": False,
                    "other_partitions_excluded": False,
                },
            )
            return
        certificate = {"targets": targets, "defense": defense, "checked_states": checked}
        components.append({"cells": cells, "certificate": certificate})
        write(folder / "certificate.json.gz", certificate)
        record = {
            "component": index,
            "cells": cells,
            "size": len(cells),
            "targets": targets,
            "allocated_real_neutral": neutral_cell,
            "native_states": result["visited"],
            "solve_seconds": solve_seconds,
            "checked_states": checked,
            "independent_replay_seconds": replay_seconds,
        }
        if len(cells) >= 10:
            record["fixed_matching_obstruction"] = minimal_obstruction(
                len(cells), targets, deadline=deadline
            )
            record["first_reply_then_matching"] = first_reply_matching(
                len(cells), targets, deadline=deadline
            )
        records.append(record)
        write(folder / "analysis.json", record)
    if sorted(reconstructed) != sorted(source["targets"]) or sorted(
        v for cells, _ in groups for v in cells
    ) != list(range(24)):
        raise ValueError("component target union or exact 24-cell partition differs")
    certificate = {
        "targets": source["targets"],
        "components": components,
        "checked_states": sum(c["certificate"]["checked_states"] for c in components),
    }
    before = LOCAL_PROOF_CACHE.stats
    replay_started = monotonic()
    checked = verify_defense(24, certificate)
    replay_seconds = monotonic() - replay_started
    if checked != certificate["checked_states"]:
        raise ValueError("ordinary composite complete replay count differs")
    output_pool = {"size": 24, "certificates": [certificate], "original_source_binding": bindings}
    write(args.output / "policy.json.gz", output_pool)
    report = {
        "verified": True,
        "source_name": args.name,
        "components": records,
        "all_original_targets_reconstructed_exactly": True,
        "all_original_cells_partitioned_exactly": True,
        "component_checker_states": checked,
        "component_checker_seconds": replay_seconds,
        "proof_cache_before": before,
        "proof_cache_after": LOCAL_PROOF_CACHE.stats,
        "original_states": source["checked_states"],
        "original_pool_bytes": pool_path.stat().st_size,
        "new_pool_bytes": (args.output / "policy.json.gz").stat().st_size,
        "policy_file_sha256": hashlib.sha256(
            (args.output / "policy.json.gz").read_bytes()
        ).hexdigest(),
        "certificate_semantic_sha256": semantic_sha256(certificate),
        "input_files": bindings,
        "seconds": monotonic() - started,
        "old_source_proof_replaced": False,
        "connected_component_is_an_indecomposability_theorem": False,
    }
    for path, expected in bindings.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("source changed during component extraction")
    write(args.output / "verification.json", report)
    print(
        json.dumps(
            {
                "name": args.name,
                "verified": True,
                "original_states": source["checked_states"],
                "new_states": checked,
                "replay_seconds": replay_seconds,
                "component_sizes": [row["size"] for row in records],
                "core_matching_obstruction_targets": [
                    len(row["fixed_matching_obstruction"].get("targets", []))
                    for row in records
                    if "fixed_matching_obstruction" in row
                ],
                "core_first_reply_sufficient": [
                    row["first_reply_then_matching"]["sufficient_strategy_found"]
                    for row in records
                    if "first_reply_then_matching" in row
                ],
                "new_pool_bytes": report["new_pool_bytes"],
                "seconds": report["seconds"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
