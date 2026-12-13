"""Resynthesize joint obligations with durable proofs and bounded unresolved skips."""

import argparse
import gzip
import hashlib
import json
from dataclasses import asdict
from functools import partial
from pathlib import Path
from time import monotonic

from connectplay.block_coverage import compose_library, line_report, search_coverage, verify_partial
from connectplay.block_grouped import (
    GroupedTiling,
    audit_geometry,
    decode_tiling,
    verify_defense,
    verify_local_certificate,
)
from connectplay.block_native import NativeLocalGame
from connectplay.joint_defense import verify_joint


def read_record(path):
    raw = path.read_bytes()
    if path.suffix == ".jsonl":
        events, truncated = [], False
        lines = raw.splitlines()
        for index, line in enumerate(lines):
            try:
                events.append(json.loads(line))
            except json.JSONDecodeError:
                if index != len(lines) - 1 or raw.endswith(b"\n"):
                    raise
                truncated = True
        if not events or events[0].get("event") != "configuration":
            raise ValueError("journal has no configuration header")
        config = events[0]
        tiling = decode_tiling(config["tiling"])
        certificates = config["baseline_certificates"]
        for event in events[1:]:
            if event["event"] == "incumbent":
                certificates = event["certificates"]
        constraints = config.get("constraints")
        record = {"schema": ("connectplay-partial-defense-v1" if constraints is None else
                             "connectplay-constrained-coverage-v1"), "tiling": config["tiling"],
                  "k": config["k"], "name": config["name"], "certificates": certificates,
                  "coverage": (None if certificates is None else
                               line_report(tiling, config["k"], certificates)),
                  "status": "recovered_journal",
                  "upper_bound": line_report(tiling, config["k"], [])["total"],
                  "attacks": [], "attack_pool": [event["witness"] for event in events
                                                   if event["event"] == "attack"],
                  "defense_pool": [event["certificate"] for event in events
                                   if event["event"] == "defense"],
                  "unresolved": [event["record"] for event in events
                                 if event["event"] == "unresolved"],
                  "parent_sha256": config["parent_sha256"],
                  "recovery": {"complete_events": len(events), "truncated_last_line": truncated}}
        if constraints is not None:
            record["constraints"] = constraints
            record["constraints_sha256"] = config["constraints_sha256"]
        return record, hashlib.sha256(raw).hexdigest()
    record = json.loads(gzip.decompress(raw) if raw.startswith(b"\x1f\x8b") else raw)
    return record, hashlib.sha256(raw).hexdigest()


def atomic_archive(path, record):
    raw = gzip.compress(json.dumps(record, separators=(",", ":")).encode(), mtime=0)
    temporary = path.with_suffix(path.suffix + ".tmp")
    temporary.write_bytes(raw)
    temporary.replace(path)
    return hashlib.sha256(raw).hexdigest()


def extract_attacks(record, size, *, verify=True):
    """Extract local witnesses; callers deferring replay must check before use."""
    schema = record.get("schema")
    if schema == "connectplay-joint-repair-v1":
        if decode_tiling(record["tiling"]).size != size:
            raise ValueError("source local size mismatch")
        witnesses = [{"targets": trial["targets"], "attack": trial["choices"],
                      "checked_states": trial["checked_states"]}
                     for trial in record["trials"] if trial["status"] == "unsafe"]
    elif schema in ("connectplay-partial-defense-v1", "connectplay-constrained-coverage-v1"):
        if decode_tiling(record["tiling"]).size != size:
            raise ValueError("source local size mismatch")
        witnesses = [*record.get("attack_pool", []), *record.get("attacks", [])]
    elif schema == "connectplay-local-attack-pool-v1":
        if record["size"] != size:
            raise ValueError("source local size mismatch")
        witnesses = record["witnesses"]
    elif record.get("status") == "unsafe" and "choices" in record:
        witnesses = [{"targets": record["targets"], "attack": record["choices"],
                      "checked_states": record["checked_states"]}]
    elif record.get("status") == "unknown":
        witnesses = []
    else:
        raise ValueError("unsupported attack source")
    unique = {}
    for witness in witnesses:
        key = tuple(sorted(witness["targets"]))
        if key in unique:
            continue
        count = (verify_local_certificate(size, list(key), witness["attack"], False)
                 if verify else witness["checked_states"])
        if count != witness["checked_states"]:
            raise ValueError("source attack replay mismatch")
        unique[key] = {"targets": list(key), "attack": witness["attack"], "checked_states": count}
    return list(unique.values())


def repeat_grouped(tiling, certificates, columns, bands):
    """Lift geometry to a superperiod, allowing independent policies in each copy."""
    if columns < 1 or bands < 1:
        raise ValueError("period multipliers must be positive")
    selected = {cert["kind"]: cert for cert in certificates}
    groups, initial = [], []
    for y in range(bands):
        for x in range(columns):
            for kind, group in enumerate(tiling.groups):
                next_kind = len(groups)
                groups.append(tuple((gx + x * tiling.columns, gy + y * tiling.bands)
                                    for gx, gy in group))
                if kind in selected:
                    initial.append({**selected[kind], "kind": next_kind})
    expanded = GroupedTiling(tiling.base, tiling.columns * columns, tiling.bands * bands,
                            tuple(groups))
    audit_geometry(expanded)
    return expanded, initial


def extract_defenses(record, size, *, verify=True):
    if record.get("schema") in ("connectplay-partial-defense-v1",
                               "connectplay-constrained-coverage-v1"):
        if decode_tiling(record["tiling"]).size != size:
            raise ValueError("source defense size mismatch")
        candidates = [*(record["certificates"] or []), *record.get("defense_pool", [])]
    elif record.get("schema") == "connectplay-local-defense-pool-v1":
        if record["size"] != size:
            raise ValueError("source defense size mismatch")
        candidates = record["certificates"]
    elif "answers" in record:
        candidates = [answer.get("expanded_certificate", answer.get("certificate"))
                      for answer in record["answers"]]
        candidates = [cert for cert in candidates if cert is not None]
    else:
        raise ValueError("unsupported defense source")
    unique = {}
    for cert in candidates:
        key = tuple(sorted(cert["targets"]))
        if key not in unique:
            if verify:
                verify_defense(size, cert)
            unique[key] = cert
    return list(unique.values())


def main():
    cli_started = monotonic()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("parent", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--native", type=Path, required=True)
    parser.add_argument("--oracle", choices=("native", "residual", "hybrid"), default="native")
    parser.add_argument("--seconds", type=float, default=600)
    parser.add_argument("--max-states", type=int, default=5_000_000)
    parser.add_argument("--max-rounds", type=int, default=100_000)
    parser.add_argument("--minimize-states", type=int, default=100_000)
    parser.add_argument("--process-timeout", type=float, default=120)
    parser.add_argument("--local-seconds", type=float, default=60)
    parser.add_argument("--seed", type=int)
    parser.add_argument("--candidate-mode", choices=("preserve_model", "improve"),
                        default="preserve_model")
    parser.add_argument("--expand-component-targets", action="store_true")
    parser.add_argument("--exclude-setup-time", action="store_true")
    parser.add_argument("--skip-unresolved", action="store_true")
    parser.add_argument("--revisit-unresolved", action="store_true")
    parser.add_argument("--resume", type=Path)
    parser.add_argument("--constraints", type=Path,
                        help="checked fixed policies and required physical lines in this period")
    parser.add_argument("--no-initial", action="store_true",
                        help="start without a feasible incumbent; required for uncompensated seeds")
    parser.add_argument("--library-only", action="store_true",
                        help="exact finite-library control under the same explicit constraints")
    parser.add_argument("--attack-source", type=Path, action="append", default=[])
    parser.add_argument("--defense-source", type=Path, action="append", default=[])
    parser.add_argument("--repeat-columns", type=int, default=1)
    parser.add_argument("--repeat-bands", type=int, default=1)
    parser.add_argument("--checkpoint-seconds", type=float, default=15)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be a new directory")
    if args.checkpoint_seconds <= 0:
        parser.error("checkpoint seconds must be positive")
    parent, parent_sha = read_record(args.parent)
    if parent.get("schema") == "connectplay-joint-repair-v1":
        verify_joint(parent)
        baseline = parent["recombined"]
    elif parent.get("schema") in ("connectplay-partial-defense-v1",
                                 "connectplay-constrained-coverage-v1"):
        verify_partial(parent)
        baseline = parent
    else:
        parser.error("parent must be a checked joint or partial defense")
    tiling, initial = repeat_grouped(GroupedTiling.from_dict(parent["tiling"]),
                                    baseline["certificates"] or [], args.repeat_columns,
                                    args.repeat_bands)
    constraints, constraints_sha = (read_record(args.constraints) if args.constraints else
                                    (parent.get("constraints"), None))
    if (parent.get("constraints") is not None and constraints != parent["constraints"]):
        parser.error("cannot override the parent's declared constraints")
    source_initial = initial
    if args.no_initial or baseline["certificates"] is None:
        initial = None
    resume, resume_sha = read_record(args.resume) if args.resume else (None, None)
    # search_coverage independently replays every imported witness before adding
    # any constraint. Deferring extraction replay avoids checking the same input
    # twice in this process; the final archived result is checked again below.
    witnesses = extract_attacks(parent, tiling.size, verify=False)
    defenses, defense_sources = [], []
    sources = []
    for source in args.attack_source:
        record, digest = read_record(source)
        extracted = extract_attacks(record, tiling.size, verify=False)
        witnesses.extend(extracted)
        sources.append({"path": str(source), "sha256": digest, "witnesses": len(extracted)})
    for source in args.defense_source:
        record, digest = read_record(source)
        extracted = extract_defenses(record, tiling.size, verify=False)
        defenses.extend(extracted)
        defense_sources.append({"path": str(source), "sha256": digest,
                                "certificates": len(extracted)})
    binary = args.native.resolve(strict=True)
    metadata = {"parent_sha256": parent_sha, "name": parent.get("name", args.parent.stem),
                "native_sha256": hashlib.sha256(binary.read_bytes()).hexdigest(),
                "resume_sha256": resume_sha, "attack_sources": sources,
                "defense_sources": defense_sources,
                "period_multipliers": [args.repeat_columns, args.repeat_bands],
                "process_timeout": args.process_timeout, "oracle": args.oracle,
                "constraints_source_sha256": constraints_sha}
    metadata["input_loading_and_verification_seconds"] = round(monotonic() - cli_started, 3)
    args.output.mkdir(parents=True)
    config = {**metadata, "tiling": asdict(tiling), "k": parent["k"],
              "baseline_coverage": (None if initial is None else
                                    line_report(tiling, parent["k"], initial)),
              "baseline_certificates": initial,
              "arguments": {key: str(value) if isinstance(value, Path) else value
                            for key, value in vars(args).items()
                            if key not in ("attack_source", "defense_source")}}
    if constraints is not None:
        config["constraints"] = constraints
        config["constraints_sha256"] = hashlib.sha256(json.dumps(
            constraints, sort_keys=True, separators=(",", ":")).encode()).hexdigest()
    (args.output / "config.json").write_text(json.dumps(config, indent=2) + "\n")
    checkpoint_time = 0

    def checkpoint(result):
        nonlocal checkpoint_time
        if monotonic() - checkpoint_time >= args.checkpoint_seconds:
            atomic_archive(args.output / "checkpoint.json.gz", {**result, **metadata})
            checkpoint_time = monotonic()

    oracle = NativeLocalGame
    oracle_options = {}
    if args.oracle == "residual":
        from connectplay.block_residual import ResidualLocalGame
        oracle = ResidualLocalGame
    elif args.oracle == "hybrid":
        from connectplay.block_hybrid import HybridLocalGame
        oracle = HybridLocalGame
        oracle_options["component_cache"] = {}
    with (args.output / "events.jsonl").open("w", buffering=1) as events:
        events.write(json.dumps({"event": "configuration", **config}) + "\n")

        def event(record):
            events.write(json.dumps(record, separators=(",", ":")) + "\n")

        if args.library_only:
            if args.resume:
                parser.error("library control does not accept resume")
            fixed_kinds = {row["kind"] for row in (constraints or {}).get("fixed", [])}
            library = [cert for cert in source_initial if cert["kind"] not in fixed_kinds]
            library.extend(defenses)
            started = monotonic()
            result = compose_library(tiling, parent["k"], library, max_seconds=args.seconds,
                                     constraints=constraints, initial=initial)
            result["seconds"] = round(monotonic() - started, 3)
            result.update(metadata)
            verification_started = monotonic()
            verify_partial(result)
            result["final_verification_seconds"] = round(monotonic() - verification_started, 3)
            digest = atomic_archive(args.output / "result.json.gz", result)
            summary = {key: result[key] for key in (
                "status", "library_size", "seconds", "setup_seconds", "search_seconds",
                "input_loading_and_verification_seconds", "final_verification_seconds")}
            summary.update(covered=None if result["coverage"] is None else
                           result["coverage"]["covered"],
                           total=line_report(tiling, parent["k"], [])["total"], sha256=digest,
                           scope="fixed policies, geometry, required lines and finite library")
            (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
            print(json.dumps(summary), flush=True)
            return
        result = search_coverage(
            tiling, parent["k"], initial=initial, resume=resume, reuse_attacks=witnesses,
            reuse_defenses=[*source_initial, *defenses],
            constraints=constraints,
            game_factory=partial(oracle, binary=binary, process_timeout=args.process_timeout,
                                 **oracle_options),
            max_states=args.max_states, max_seconds=args.seconds, max_rounds=args.max_rounds,
            minimize_states=args.minimize_states, seed=args.seed,
            candidate_mode=args.candidate_mode,
            expand_components=args.expand_component_targets,
            exclude_setup=args.exclude_setup_time,
            on_local_limit="skip" if args.skip_unresolved else "stop",
            local_seconds=args.local_seconds, revisit_unresolved=args.revisit_unresolved,
            share_attacks=True, on_checkpoint=checkpoint, on_event=event)
    result.update(metadata)
    verification_started = monotonic()
    verify_partial(result)
    result["final_verification_seconds"] = round(monotonic() - verification_started, 3)
    digest = atomic_archive(args.output / "result.json.gz", result)
    atomic_archive(args.output / "checkpoint.json.gz", result)
    summary = {key: result[key] for key in (
        "name", "status", "rounds", "local_calls", "local_states", "seconds", "upper_bound",
        "setup_seconds", "search_seconds",
        "oracle_solve_seconds", "certificate_generation_seconds",
        "generated_certificate_replay_seconds", "input_loading_and_verification_seconds",
        "final_verification_seconds",
        "limits", "parent_sha256", "native_sha256", "resume_sha256", "period_multipliers",
        "minimize_calls", "minimize_limits", "heuristic_skips", "upper_bound_basis")}
    summary.update(covered=None if result["coverage"] is None else result["coverage"]["covered"],
                   total=line_report(tiling, parent["k"], [])["total"],
                   attacks=len(result["attacks"]), sha256=digest,
                   unique_attack_cores=len(result["attack_pool"]),
                   defense_pool=len(result["defense_pool"]),
                   unresolved_records=len(result["unresolved"]))
    (args.output / "summary.json").write_text(json.dumps(summary, indent=2) + "\n")
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
