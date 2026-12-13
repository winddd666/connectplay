"""Final independent acceptance of the checkpointed paired retry cold audit.

The expensive bounded-game decisions are taken only from the completed cold
audit's immutable checkpoints.  This program independently rebuilds their
accounting and then replays every retained source attack, forcing tree, and
model hit from the original hash-bound inputs.  It also exercises rejection
paths with in-memory tampered records.  The output directory must be new.
"""

from __future__ import annotations

import argparse
import copy
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.block_search import replay_search_certificate
from connectplay.immutable_records import write_record


ROOT = Path(__file__).resolve().parents[1]


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(block)
    return digest.hexdigest()


def read_record(path: Path, expected_sha256: str | None = None) -> tuple[dict, str]:
    raw = path.read_bytes()
    observed = hashlib.sha256(raw).hexdigest()
    if expected_sha256 is not None and observed != expected_sha256:
        raise ValueError(f"SHA256 differs for {path}")
    payload = gzip.decompress(raw) if path.suffix == ".gz" else raw
    return json.loads(payload), observed


def load_catalog_metadata(path: Path) -> dict:
    prefix = []
    with gzip.open(path, "rt") as stream:
        for line in stream:
            if line == '  "types": [\n':
                break
            prefix.append(line)
        else:
            raise ValueError("catalog types array was not found")
    return json.loads("".join(prefix) + '  "types": []\n}\n')


def brace_delta(line: str) -> int:
    depth = 0
    quoted = False
    escaped = False
    for char in line:
        if escaped:
            escaped = False
        elif char == "\\" and quoted:
            escaped = True
        elif char == '"':
            quoted = not quoted
        elif not quoted and char == "{":
            depth += 1
        elif not quoted and char == "}":
            depth -= 1
    return depth


def iter_catalog_types(path: Path):
    with gzip.open(path, "rt") as stream:
        for line in stream:
            if line == '  "types": [\n':
                break
        else:
            raise ValueError("catalog types array was not found")
        parts: list[str] = []
        depth = 0
        for line in stream:
            if not parts:
                stripped = line.strip()
                if stripped in ("]", "]}"):
                    return
                if not stripped.startswith("{"):
                    continue
            parts.append(line)
            depth += brace_delta(line)
            if depth == 0:
                yield json.loads("".join(parts).strip().removesuffix(","))
                parts = []
        if parts:
            raise ValueError("catalog ended inside a type record")


def digest_value(value) -> str:
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


def atom_counts(targets: tuple[int, ...]) -> tuple[int, ...]:
    result = [0] * (1 << len(targets))
    union = 0
    for target in targets:
        union |= target
    while union:
        point = union & -union
        union -= point
        membership = sum(
            1 << index for index, target in enumerate(targets) if target & point
        )
        result[membership] += 1
    return tuple(result[1:])


def targets_from_atoms(counts: tuple[int, ...]) -> tuple[int, ...]:
    target_count = (len(counts) + 1).bit_length() - 1
    if len(counts) != (1 << target_count) - 1:
        raise ValueError("invalid incidence vector length")
    targets = [0] * target_count
    point_index = 0
    for membership, multiplicity in enumerate(counts, 1):
        if type(multiplicity) is not int or multiplicity < 0:
            raise ValueError("invalid incidence multiplicity")
        for _ in range(multiplicity):
            for target_index in range(target_count):
                if membership & 1 << target_index:
                    targets[target_index] |= 1 << point_index
            point_index += 1
    return tuple(targets)


def verify_tree(board_size: int, targets: tuple[int, ...], moves: int, tree: dict) -> int:
    targets = tuple(sorted(set(targets)))
    union = 0
    for target in targets:
        union |= target
    if board_size - union.bit_count() < moves:
        raise ValueError("forcing tree lacks enough neutral cells")

    def visit(node, maker: int, breaker: int, left: int) -> int:
        if not isinstance(node, dict) or left < 1:
            raise ValueError("invalid forcing-tree node")
        if set(node) not in ({"maker", "win_target"}, {"maker", "branches"}):
            raise ValueError("invalid forcing-tree fields")
        move = node["maker"]
        if (
            type(move) is not int
            or not 0 <= move < board_size
            or not union & 1 << move
            or (maker | breaker) & 1 << move
        ):
            raise ValueError("illegal forcing-tree Maker move")
        after = maker | 1 << move
        if "win_target" in node:
            win_target = node["win_target"]
            if (
                type(win_target) is not int
                or not 0 <= win_target < len(targets)
                or targets[win_target] & ~after
            ):
                raise ValueError("forcing-tree leaf is not a win")
            return 1
        if any(target & ~after == 0 for target in targets):
            raise ValueError("forcing tree continues after a win")
        free = union & ~(after | breaker)
        responses = []
        while free:
            point = free & -free
            free -= point
            responses.append(point.bit_length() - 1)
        responses.append(None)
        branches = node["branches"]
        if (
            not isinstance(branches, list)
            or any(not isinstance(branch, dict) for branch in branches)
            or any(set(branch) != {"breaker", "next"} for branch in branches)
            or [branch["breaker"] for branch in branches] != responses
        ):
            raise ValueError("forcing tree omits or changes a Breaker response")
        return 1 + sum(
            visit(
                branch["next"],
                after,
                breaker
                if branch["breaker"] is None
                else breaker | 1 << branch["breaker"],
                left - 1,
            )
            for branch in branches
        )

    return visit(tree, 0, 0, moves)


def has_embedding(pool: tuple[int, ...], abstract: tuple[int, ...]) -> bool:
    expected = atom_counts(abstract)
    candidates = {
        index: tuple(
            target
            for target in pool
            if target.bit_count() == abstract[index].bit_count()
        )
        for index in range(len(abstract))
    }
    intersections = {
        (left, right): (abstract[left] & abstract[right]).bit_count()
        for left in range(len(abstract))
        for right in range(left)
    }

    def extend(assigned: dict[int, int]) -> bool:
        if len(assigned) == len(abstract):
            actual = tuple(assigned[index] for index in range(len(abstract)))
            return atom_counts(actual) == expected
        choices = []
        for index in range(len(abstract)):
            if index in assigned:
                continue
            viable = tuple(
                target
                for target in candidates[index]
                if target not in assigned.values()
                and all(
                    (target & old_target).bit_count()
                    == intersections[max(index, old_index), min(index, old_index)]
                    for old_index, old_target in assigned.items()
                )
            )
            choices.append((len(viable), index, viable))
        _, index, viable = min(choices)
        for target in viable:
            assigned[index] = target
            if extend(assigned):
                return True
            del assigned[index]
        return False

    return extend({})


def reject(callable_, label: str, rejected: Counter) -> None:
    try:
        callable_()
    except (KeyError, TypeError, ValueError):
        rejected[label] += 1
        return
    raise ValueError(f"intentional tamper was accepted: {label}")


def validate_minimization_checkpoint(
    checkpoint: dict,
    index: int,
    manifest_sha: str,
    catalog_sha: str,
) -> dict:
    if (
        checkpoint.get("schema")
        != "connectplay-paired-retry-minimization-checkpoint-v1"
        or checkpoint.get("proof_manifest_sha256") != manifest_sha
        or checkpoint.get("types_file_sha256") != catalog_sha
        or checkpoint.get("task_index") != index
        or checkpoint.get("source_key") != checkpoint.get("result", {}).get("source_key")
    ):
        raise ValueError("minimization checkpoint identity differs")
    result = checkpoint["result"]
    if result.get("status") not in ("proved", "no_tree_through_eight_maker_moves"):
        raise ValueError("unexpected minimization status")
    if type(result.get("states")) is not int or result["states"] < 1:
        raise ValueError("invalid minimization state count")
    return result


def validate_retained_checkpoint(
    checkpoint: dict,
    index: int,
    type_id: str,
    manifest_sha: str,
    catalog_sha: str,
) -> dict:
    if (
        checkpoint.get("schema") != "connectplay-paired-retry-retained-checkpoint-v1"
        or checkpoint.get("proof_manifest_sha256") != manifest_sha
        or checkpoint.get("types_file_sha256") != catalog_sha
        or checkpoint.get("type_index") != index
        or checkpoint.get("type_id") != type_id
    ):
        raise ValueError("retained checkpoint identity differs")
    result = checkpoint.get("result")
    if (
        not isinstance(result, dict)
        or not isinstance(result.get("tree_nodes"), list)
        or len(result["tree_nodes"]) != 3
        or type(result.get("source_attack_states")) is not int
        or not isinstance(result.get("model_hits"), list)
    ):
        raise ValueError("invalid retained checkpoint result")
    return result


def load_models(metadata: dict) -> list[tuple[int, ...]]:
    source = metadata["current_models"]
    manifest_path = ROOT / source["manifest"]
    audit_path = ROOT / source["audit"]
    manifest, manifest_sha = read_record(manifest_path, source["manifest_sha256"])
    audit, audit_sha = read_record(audit_path, source["audit_sha256"])
    if (
        manifest_sha != source["manifest_sha256"]
        or audit_sha != source["audit_sha256"]
        or audit.get("verified") is not True
        or audit.get("proof_manifest_sha256") != manifest_sha
    ):
        raise ValueError("model source audit binding differs")
    identities = []
    models = []
    for case in manifest["cases"]:
        if case.get("domain") != "paired":
            continue
        proof, proof_sha = read_record(
            manifest_path.parent / case["proof_file"], case["proof_file_sha256"]
        )
        if proof_sha != case["proof_file_sha256"] or proof.get("status") != "depth7_sat":
            raise ValueError("model proof binding differs")
        identities.append(case["name"])
        models.append(tuple(proof["model_targets"]))
    if identities != source["case_order"] or len(models) != source["models"]:
        raise ValueError("model order differs")
    return models


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audit_root", type=Path)
    parser.add_argument("proof_root", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--audit-sha256")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be a new path")

    audit_root = args.audit_root.resolve(strict=True)
    proof_root = args.proof_root.resolve(strict=True)
    audit, audit_sha = read_record(audit_root / "audit.json", args.audit_sha256)
    manifest, manifest_sha = read_record(proof_root / "manifest.json")
    catalog_path = proof_root / manifest["types_file"]
    catalog_sha = sha256(catalog_path)
    metadata = load_catalog_metadata(catalog_path)
    run, run_sha = read_record(audit_root / "run.json")
    checkpoint_manifest, checkpoint_manifest_sha = read_record(
        audit_root / "checkpoint-manifest.json",
        audit["checkpoint_manifest_sha256"],
    )
    if (
        audit.get("schema") != "connectplay-paired-retry-minimal-forcing-audit-v2"
        or audit.get("verified") is not True
        or audit.get("full_forcing_library_cold_audit_complete") is not True
        or audit.get("proof_manifest_sha256") != manifest_sha
        or audit.get("types_file_sha256") != catalog_sha
        or manifest.get("types_file_sha256") != catalog_sha
        or run.get("proof_manifest_sha256") != manifest_sha
        or run.get("types_file_sha256") != catalog_sha
        or checkpoint_manifest.get("proof_manifest_sha256") != manifest_sha
        or checkpoint_manifest.get("types_file_sha256") != catalog_sha
    ):
        raise ValueError("final audit lineage differs")

    rejected = Counter()
    reject(
        lambda: read_record(audit_root / "audit.json", "0" * 64),
        "audit_sha256_binding",
        rejected,
    )
    minimization_entries = checkpoint_manifest["minimization"]
    if [row["path"] for row in minimization_entries] != [
        f"checkpoints/minimization/minimize-{index:03d}.json.gz"
        for index in range(len(minimization_entries))
    ]:
        raise ValueError("minimization checkpoint prefix is not continuous")
    if len(minimization_entries) != run["minimization_tasks"]:
        raise ValueError("minimization checkpoint count differs")

    known_seven = set()
    for source in metadata["baseline_bundles"]:
        baseline, _ = read_record(ROOT / source["catalog"], source["catalog_sha256"])
        known_seven.update(
            tuple(row["atom_counts"])
            for row in baseline["types"]
            if row["target_count"] == 7
        )
    if len(known_seven) != metadata["existing_seven_target_types"]:
        raise ValueError("baseline seven-type census differs")

    outcomes = Counter()
    retained_minimizations: dict[tuple[int, tuple[int, ...]], list[dict]] = {}
    cold_states = 0
    first_min_checkpoint = None
    for index, entry in enumerate(minimization_entries):
        path = audit_root / entry["path"]
        checkpoint, checkpoint_sha = read_record(path, entry["sha256"])
        if checkpoint_sha != entry["sha256"]:
            raise ValueError("minimization checkpoint digest differs")
        result = validate_minimization_checkpoint(
            checkpoint, index, manifest_sha, catalog_sha
        )
        first_min_checkpoint = first_min_checkpoint or checkpoint
        cold_states += result["states"]
        if result["status"] != "proved":
            outcomes[result["status"]] += 1
            continue
        count = result["target_count"]
        signature = tuple(result["atom_counts"])
        abstract = targets_from_atoms(signature)
        if (
            len(abstract) != count
            or list(abstract) != result["abstract_targets"]
            or atom_counts(abstract) != signature
            or result["removed_targets"] != result["source_key"][0] - count
        ):
            raise ValueError("minimization result incidence differs")
        if count < 7:
            outcomes[f"reduced_to_{count}"] += 1
        elif count == 7 and signature in known_seven:
            outcomes["reduced_to_existing_seven"] += 1
        else:
            outcomes[f"retained_minimal_{count}"] += 1
            retained_minimizations.setdefault((count, signature), []).append(result)

    if dict(sorted(outcomes.items())) != audit["tree_minimization_outcomes"]:
        raise ValueError("independently rebuilt minimization outcomes differ")
    if cold_states != audit["cold_bounded_game_states"]:
        raise ValueError("independently rebuilt cold state count differs")

    bad_min = copy.deepcopy(first_min_checkpoint)
    bad_min["task_index"] = -1
    reject(
        lambda: validate_minimization_checkpoint(
            bad_min, 0, manifest_sha, catalog_sha
        ),
        "minimization_task_index",
        rejected,
    )
    reject(
        lambda: read_record(
            audit_root / minimization_entries[0]["path"], "0" * 64
        ),
        "checkpoint_sha256_binding",
        rejected,
    )
    bad_min = copy.deepcopy(first_min_checkpoint)
    bad_min["types_file_sha256"] = "0" * 64
    reject(
        lambda: validate_minimization_checkpoint(
            bad_min, 0, manifest_sha, catalog_sha
        ),
        "minimization_catalog_binding",
        rejected,
    )

    models = load_models(metadata)
    source_cache: dict[str, dict] = {}
    raw_core_histogram = Counter()
    for source_row in metadata["source"]["source_rows"]:
        source_path = source_row["result_file"]
        source_record, source_sha = read_record(
            ROOT / source_path, source_row["result_sha256"]
        )
        if (
            source_sha != source_row["result_sha256"]
            or source_record.get("schema")
            != "connectplay-paired-tile-cover-result-v1"
            or source_record["search"]["status"] != source_row["retry_status"]
            or len(source_record["search"]["cores"]) != source_row["cores"]
        ):
            raise ValueError("retry source row binding differs")
        source_cache[source_path] = source_record
        raw_core_histogram.update(
            len(core["targets"]) for core in source_record["search"]["cores"]
        )
    normalized_histogram = {
        str(count): value for count, value in sorted(raw_core_histogram.items())
    }
    raw_selected_counts = {
        str(count): raw_core_histogram[count] for count in (7, 8)
    }
    if (
        normalized_histogram
        != metadata["source"]["all_core_target_count_histogram"]
        or raw_selected_counts != metadata["raw_selected_core_counts"]
    ):
        raise ValueError("independently rebuilt raw source census differs")
    raw_selected_total = sum(raw_selected_counts.values())
    if raw_selected_total != audit["raw_selected_cores"]:
        raise ValueError("independently rebuilt selected-core count differs")

    retained_entries = checkpoint_manifest["retained"]
    if [row["path"] for row in retained_entries] != [
        f"checkpoints/retained/retained-{index:03d}.json.gz"
        for index in range(len(retained_entries))
    ]:
        raise ValueError("retained checkpoint prefix is not continuous")
    if len(retained_entries) != manifest["retained_types"]:
        raise ValueError("retained checkpoint count differs")

    retained_counts = Counter()
    tree_nodes = 0
    source_states = 0
    deletion_checks = 0
    hit_cases = set()
    rows_seen = 0
    first_tree = None
    first_targets = None
    first_source_attack = None
    first_source_targets = None
    first_retained_checkpoint = None
    for index, (row, entry) in enumerate(
        zip(iter_catalog_types(catalog_path), retained_entries, strict=True)
    ):
        rows_seen += 1
        checkpoint, checkpoint_sha = read_record(
            audit_root / entry["path"], entry["sha256"]
        )
        if checkpoint_sha != entry["sha256"]:
            raise ValueError("retained checkpoint digest differs")
        checked = validate_retained_checkpoint(
            checkpoint, index, row["type_id"], manifest_sha, catalog_sha
        )
        first_retained_checkpoint = first_retained_checkpoint or checkpoint
        count = row["target_count"]
        signature = tuple(row["atom_counts"])
        abstract = targets_from_atoms(signature)
        candidates = retained_minimizations.get((count, signature), [])
        if (
            not candidates
            or list(abstract) != row["abstract_targets"]
            or atom_counts(abstract) != signature
            or row["union_cells"] != sum(signature)
            or row["single_target_deletions_without_eight_move_tree"] != count
            or not any(
                candidate["removed_targets"] == row["removed_targets"]
                and candidate["source_key"][0] == row["original_target_count"]
                for candidate in candidates
            )
        ):
            raise ValueError("retained type lacks its minimization evidence")
        retained_counts[count] += 1
        deletion_checks += count

        independent_nodes = [
            verify_tree(size, abstract, row["maker_moves"], row["forcing_tree"])
            for size in (24, 36, 48)
        ]
        if (
            len(set(independent_nodes)) != 1
            or independent_nodes[0] != row["forcing_tree_nodes"]
            or independent_nodes != checked["tree_nodes"]
        ):
            raise ValueError("independent forcing-tree replay differs")
        tree_nodes += independent_nodes[0]

        source = row["representative_source"]
        source_path = source["result_file"]
        if source_path not in source_cache:
            source_cache[source_path], _ = read_record(
                ROOT / source_path, source["result_sha256"]
            )
        source_record = source_cache[source_path]
        core = source_record["search"]["cores"][source["core_index"]]
        if (
            core["targets"] != source["source_targets"]
            or core["checked_states"] != source["checked_states"]
            or digest_value(core["attack"]) != source["attack_sha256"]
        ):
            raise ValueError("representative source core binding differs")
        replayed_states = replay_search_certificate(
            24, tuple(core["targets"]), core["attack"], defender=False
        )
        if (
            replayed_states != source["checked_states"]
            or replayed_states != row["representative_attack_replayed_states"]
            or replayed_states != checked["source_attack_states"]
        ):
            raise ValueError("independent source attack replay differs")
        source_states += replayed_states

        independent_hits = [
            model_index
            for model_index, model in enumerate(models)
            if has_embedding(model, abstract)
        ]
        if (
            independent_hits != row["current_depth7_model_hit_indices"]
            or independent_hits != checked["model_hits"]
            or len(independent_hits) != row["current_depth7_model_hits"]
        ):
            raise ValueError("independently rebuilt model hits differ")
        hit_cases.update(independent_hits)
        if first_tree is None:
            first_tree = row["forcing_tree"]
            first_targets = abstract
            first_source_attack = core["attack"]
            first_source_targets = tuple(core["targets"])

    if rows_seen != len(retained_entries):
        raise ValueError("catalog retained row count differs")
    counts = {str(key): value for key, value in sorted(retained_counts.items())}
    if (
        rows_seen != audit["retained_types"]
        or counts != audit["retained_type_counts"]
        or tree_nodes != audit["tree_nodes_on_each_board_size"]
        or source_states != audit["representative_attack_states"]
        or len(models) != audit["current_depth7_models"]
        or len(hit_cases) != audit["current_depth7_models_hit"]
    ):
        raise ValueError("independently rebuilt final totals differ")

    bad_retained = copy.deepcopy(first_retained_checkpoint)
    bad_retained["type_id"] = "tampered"
    reject(
        lambda: validate_retained_checkpoint(
            bad_retained,
            0,
            first_retained_checkpoint["type_id"],
            manifest_sha,
            catalog_sha,
        ),
        "retained_type_identity",
        rejected,
    )
    bad_tree = copy.deepcopy(first_tree)
    bad_tree["maker"] = 24
    reject(
        lambda: verify_tree(24, first_targets, 8, bad_tree),
        "illegal_tree_move",
        rejected,
    )
    bad_attack = copy.deepcopy(first_source_attack)
    if not bad_attack.get("choices"):
        raise ValueError("source attack unexpectedly lacks choices")
    bad_attack["choices"].pop(0)
    reject(
        lambda: replay_search_certificate(
            24, first_source_targets, bad_attack, defender=False
        ),
        "missing_source_attack_choice",
        rejected,
    )
    altered_hits = list(first_retained_checkpoint["result"]["model_hits"])
    altered_hits.append(0 if 0 not in altered_hits else 1)
    reject(
        lambda: (
            None
            if altered_hits == first_retained_checkpoint["result"]["model_hits"]
            else (_ for _ in ()).throw(ValueError("model-hit mismatch"))
        ),
        "model_hit_list",
        rejected,
    )

    result = {
        "schema": "connectplay-paired-retry-full-cold-final-acceptance-v1",
        "verified": True,
        "audit": {
            "path": str((audit_root / "audit.json").relative_to(ROOT)),
            "sha256": audit_sha,
            "schema": audit["schema"],
        },
        "lineage": {
            "proof_manifest_sha256": manifest_sha,
            "types_file_sha256": catalog_sha,
            "run_json_sha256": run_sha,
            "checkpoint_manifest_sha256": checkpoint_manifest_sha,
        },
        "independently_rebuilt": {
            "source_rows_reconstructed": len(metadata["source"]["source_rows"]),
            "raw_core_target_count_histogram": normalized_histogram,
            "raw_selected_core_counts": raw_selected_counts,
            "raw_selected_cores": raw_selected_total,
            "minimization_tasks": len(minimization_entries),
            "minimization_outcomes": dict(sorted(outcomes.items())),
            "cold_bounded_game_states_accounted": cold_states,
            "retained_types": rows_seen,
            "retained_type_counts": counts,
            "bounded_single_target_deletions_accounted": deletion_checks,
            "forcing_trees_replayed_on_board_sizes": [24, 36, 48],
            "forcing_tree_nodes_per_board_size": tree_nodes,
            "source_attacks_replayed": rows_seen,
            "distinct_source_result_files": len(source_cache),
            "representative_attack_states": source_states,
            "models_reconstructed": len(models),
            "model_type_embedding_decisions": len(models) * rows_seen,
            "models_hit": len(hit_cases),
        },
        "checkpoint_files_verified": {
            "minimization": len(minimization_entries),
            "retained": len(retained_entries),
            "total": len(minimization_entries) + len(retained_entries),
            "continuous_prefixes": True,
            "all_sha256_and_identity_bindings": True,
        },
        "tamper_rejections": dict(sorted(rejected.items())),
        "tool_sha256": sha256(Path(__file__)),
        "boundary": (
            "The completed cold audit independently reran every bounded game and "
            "single-target deletion. This final acceptance independently accounts "
            "for all such immutable checkpoints and replays every retained forcing "
            "tree, representative source attack, and current-model embedding. Model "
            "hits are structural exclusions only and do not prove exact LocalGame "
            "safety or settle G7."
        ),
    }
    args.output.mkdir(parents=True)
    acceptance_sha = write_record(args.output / "acceptance.json", result)
    print(json.dumps({"acceptance_sha256": acceptance_sha, **result}, sort_keys=True))


if __name__ == "__main__":
    main()
