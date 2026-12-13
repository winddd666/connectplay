"""Diagnose exact isomorphisms and search certified conditional split defenses."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from concurrent.futures import ProcessPoolExecutor, as_completed
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay.block_native import NativeLocalGame
from connectplay.block_residual import ResidualLocalGame, replay_residual
from connectplay.block_search import LocalGame, SearchLimit
from connectplay.joint_structure import (
    SplitSearch,
    isomorphism_classes,
    root_split_certificate,
    static_pairing,
    static_split_defense,
    verify_structure,
)


def run(index, targets, output, *, size, depth, swaps, seconds, max_states, binary):
    started = monotonic()
    factory = LocalGame if binary is None else partial(NativeLocalGame, binary=binary)
    solver = SplitSearch(size, targets, game_factory=factory, seconds=seconds,
                         max_states=max_states, max_swaps=swaps)
    answer = {"schema": "connectplay-joint-structure-v1", "index": index,
              "size": size, "targets": targets,
              "scope": {"reply_depth": depth, "max_swaps": swaps,
                        "child_max_states": max_states, "seconds": seconds},
              "status": "unknown"}
    try:
        answer["static_pairing"] = static_pairing(size, targets, max_nodes=1_000_000,
                                                   deadline=solver.deadline)
        strategy = solver.solve(depth)
        if strategy is None:
            answer["status"] = "no_strategy_in_tested_family"
            answer["exhaustive_within_family"] = not solver.stats["child_unknown"]
        else:
            answer["strategy"] = strategy
            answer["verification"] = verify_structure(size, targets, strategy)
            answer["status"] = "safe"
    except SearchLimit as error:
        answer["reason"] = str(error)
    answer["stats"] = dict(solver.stats)
    answer["seconds"] = round(monotonic() - started, 4)
    raw = gzip.compress(json.dumps(answer, separators=(",", ":")).encode(), mtime=0)
    path = output / f"question-{index:02d}.json.gz"
    path.write_bytes(raw)
    return {"index": index, "status": answer["status"], "seconds": answer["seconds"],
            "sha256": hashlib.sha256(raw).hexdigest(), "stats": answer["stats"],
            "static_pairing": answer.get("static_pairing"),
            "verification": answer.get("verification")}


def screen(index, targets, output, *, size, seconds, max_states, binary, residual_binary,
           prove_safe=False):
    """Identify genuine cooperation candidates before attempting large proofs."""
    started = monotonic()
    factory = LocalGame if binary is None else partial(NativeLocalGame, binary=binary)
    answer = {"schema": "connectplay-joint-structure-screen-v1", "index": index,
              "size": size, "targets": targets, "status": "unknown"}
    try:
        certificate = static_split_defense(size, targets, game_factory=factory,
                                           max_states=250_000, seconds=min(seconds, 5))
    except SearchLimit:
        certificate = None
    if certificate is not None:
        answer.update(status="safe_static_split", certificate=certificate)
    else:
        game = ResidualLocalGame(size, targets, max_states, binary=residual_binary,
                                 deadline=started + seconds, process_timeout=seconds)
        try:
            if game.safe():
                if prove_safe:
                    proof = game.certificate(True)
                    checked = replay_residual(size, targets, proof, True)
                    answer.update(status="safe_joint", certificate={"targets": targets,
                                  "defense": proof, "checked_states": checked})
                else:
                    # Coverage must wait for a replayed structural or DAG witness.
                    answer.update(status="safe_oracle_candidate", proof_status="unverified")
            else:
                proof = game.certificate(False)
                checked = replay_residual(size, targets, proof, False)
                answer.update(status="unsafe", attack=proof, checked_states=checked)
        except SearchLimit as error:
            answer["reason"] = str(error)
        answer["local_states"] = game.visited
    answer["seconds"] = round(monotonic() - started, 4)
    raw = gzip.compress(json.dumps(answer, separators=(",", ":")).encode(), mtime=0)
    (output / f"question-{index:03d}.json.gz").write_bytes(raw)
    return {**{key: answer[key] for key in ("index", "status", "seconds")},
            "sha256": hashlib.sha256(raw).hexdigest()}


def export_components(frontier, directory):
    """Export all isomorphic copies in their original frontier cell coordinates."""
    questions = frontier["questions"]
    size = frontier["size"]
    batch = json.loads((directory / "isomorphisms.json").read_text())
    results = []
    for group in batch["classes"]:
        path = directory / f"question-{group['representative']:02d}.json.gz"
        answer = json.loads(gzip.decompress(path.read_bytes()))
        if answer["status"] != "safe" or answer["strategy"]["type"] != "split":
            continue
        for member in group["members"]:
            index, mapping = member["index"], member["mapping"]
            requested = questions[index]["targets"]
            transformed = {sum(1 << mapping[i] for i in range(size) if t >> i & 1)
                           for t in group["targets"]}
            if transformed != set(requested):
                raise ValueError("unverified isomorphism mapping")
            certificate = root_split_certificate(size, requested, answer["strategy"],
                                                 mapping=mapping)
            expanded = root_split_certificate(size, requested, answer["strategy"],
                                              mapping=mapping, expanded=True)
            results.append({"frontier_index": index, "requested": requested,
                            "occurrences": questions[index].get("occurrences", []),
                            "representative": group["representative"], "mapping": mapping,
                            "proof_sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
                            "certificate": certificate, "expanded_certificate": expanded})
    report = {"schema": "connectplay-joint-component-frontier-v1", "size": size,
              "frontier_sha256": batch["frontier_sha256"],
              "answers": sorted(results, key=lambda row: row["frontier_index"])}
    raw = gzip.compress(json.dumps(report, separators=(",", ":")).encode(), mtime=0)
    path = directory / "component-frontier.json.gz"
    path.write_bytes(raw)
    print(json.dumps({"component_answers": len(results),
                      "component_frontier_sha256": hashlib.sha256(raw).hexdigest()}), flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path)
    parser.add_argument("--screen-residual", type=Path)
    parser.add_argument("--prove-safe", action="store_true")
    parser.add_argument("--workers", type=int, default=1)
    parser.add_argument("--depth", type=int, default=1)
    parser.add_argument("--swaps", type=int, default=0)
    parser.add_argument("--seconds", type=float, default=60)
    parser.add_argument("--max-states", type=int, default=500_000)
    parser.add_argument("--isomorphism-only", action="store_true")
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    if (args.workers < 1 or args.depth < 0 or args.swaps < 0
            or args.seconds <= 0 or args.max_states < 0):
        parser.error("invalid budgets")
    if args.prove_safe and args.screen_residual is None:
        parser.error("--prove-safe requires --screen-residual")
    data = json.loads(args.frontier.read_text())
    size, questions = data["size"], data["questions"]
    args.output.mkdir(parents=True)
    started = monotonic()
    groups = isomorphism_classes(size, questions)
    report = {"schema": "connectplay-joint-structure-batch-v1", "size": size,
              "frontier_sha256": hashlib.sha256(args.frontier.read_bytes()).hexdigest(),
              "question_count": len(questions), "classes": groups}
    (args.output / "isomorphisms.json").write_text(json.dumps(report, indent=2) + "\n")
    print(json.dumps({"question_count": len(questions), "isomorphism_classes": len(groups)}),
          flush=True)
    if args.isomorphism_only:
        return
    results = []
    with ProcessPoolExecutor(max_workers=args.workers) as pool:
        common = {"size": size, "seconds": args.seconds, "max_states": args.max_states,
                  "binary": None if args.native is None else args.native.resolve()}
        if args.screen_residual is None:
            pending = [pool.submit(run, group["representative"], group["targets"],
                                   args.output.resolve(), depth=args.depth, swaps=args.swaps,
                                   **common) for group in groups]
        else:
            pending = [pool.submit(screen, group["representative"], group["targets"],
                                   args.output.resolve(),
                                   residual_binary=args.screen_residual.resolve(),
                                   prove_safe=args.prove_safe, **common)
                       for group in groups]
        for future in as_completed(pending):
            result = future.result()
            results.append(result)
            if args.screen_residual is None or result["status"] != "unsafe":
                print(json.dumps(result), flush=True)
    report["results"] = sorted(results, key=lambda row: row["index"])
    report["counts"] = dict(Counter(row["status"] for row in results))
    report["elapsed_seconds"] = round(monotonic() - started, 4)
    report["limits"] = {"depth": args.depth, "swaps": args.swaps, "seconds": args.seconds,
                        "max_states": args.max_states, "workers": args.workers}
    if args.native is not None:
        report["native_sha256"] = hashlib.sha256(args.native.read_bytes()).hexdigest()
    if args.screen_residual is not None:
        report["residual_native_sha256"] = hashlib.sha256(
            args.screen_residual.read_bytes()).hexdigest()
    (args.output / "summary.json").write_text(json.dumps(report, indent=2) + "\n")
    if args.screen_residual is None:
        export_components(data, args.output)
    else:
        print(json.dumps({"counts": report["counts"], "seconds": report["elapsed_seconds"]}),
              flush=True)


if __name__ == "__main__":
    main()
