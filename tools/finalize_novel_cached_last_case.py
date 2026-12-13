"""Finish exactly novel triple 173 and bind it to the original 234-case audit.

The cached validator has a separately accepted identity. This supplement never
represents its result as having been produced by the original frozen auditor.
"""

from __future__ import annotations

import argparse
from collections import Counter
from datetime import UTC, datetime
import hashlib
import json
import os
from pathlib import Path
import resource
import signal
import sys
import time

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "certificates/defense-novel-structural-forcing-v1"
ACCEPTANCE = BASE / "incidence-cache-supplement-v1/acceptance-v1.json"
ACCEPTANCE_SHA = "59e9696182615800c6d57123518e0d7da9a40a9fceb7e2fb256e51b6e18136c6"
CHECKPOINT = BASE / "cached-terminal-audit-v1/original-checkpoint/rolling-checkpoint.json"
CHECKPOINT_SHA = "f02feef5f82a85adf7e5a00efd6c2fc674cd8869e483e59ee6a0f93971994545"


def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def write(path, value):
    raw = (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(raw)
        stream.flush()
        os.fsync(stream.fileno())
    return hashlib.sha256(raw).hexdigest()


def sources():
    files = {Path(__file__).resolve()}
    for module in tuple(sys.modules.values()):
        filename = getattr(module, "__file__", None)
        if filename:
            path = Path(filename).resolve()
            if path.suffix == ".py" and (
                path.is_relative_to(ROOT / "tools")
                or path.is_relative_to(ROOT / "src/connectplay")
            ):
                files.add(path)
    return {str(path.relative_to(ROOT)): digest(path) for path in sorted(files)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.resolve().parent != BASE / "cached-terminal-audit-v1":
        parser.error("output must be a new direct child of the supplement root")
    args.output.mkdir(exist_ok=False)
    resource.setrlimit(resource.RLIMIT_AS, (1024**3, 1024**3))
    os.sched_setaffinity(0, {6})
    if os.getpriority(os.PRIO_PROCESS, 0) < 19:
        os.nice(19 - os.getpriority(os.PRIO_PROCESS, 0))

    def stop(signum, frame):
        raise SystemExit(128 + signum)

    signal.signal(signal.SIGTERM, stop)
    signal.signal(signal.SIGINT, stop)
    started = time.monotonic()
    final = {"schema": "connectplay-novel-cached-terminal-lifecycle-v1",
             "status": "partial", "case_index": 173, "audit_sha256": None}
    try:
        from connectplay.immutable_records import read_record
        from tools.audit_novel_structural_forcing_cached import audit_triple, cache_stats
        from tools.audit_novel_structural_forcing_resume import load_scope, audit_row_from_manifest
        from tools.audit_novel_structural_forcing_rolling_resume import validate_rolling_checkpoint

        acceptance, _ = read_record(ACCEPTANCE, ACCEPTANCE_SHA)
        expected_sources = {
            "cached_wrapper": "tools/audit_novel_structural_forcing_cached.py",
            "frozen_novel_auditor": "tools/audit_novel_structural_forcing_screen.py",
            "frozen_incidence": "tools/audit_paired_structural_forcing.py",
        }
        if acceptance.get("verified") is not True or any(
            digest(ROOT / path) != acceptance["sources"][name]
            for name, path in expected_sources.items()
        ):
            raise ValueError("cached validator acceptance source binding differs")
        manifest, manifest_sha, paired, triples, dependencies = load_scope(
            BASE / "assembled-complete-r1"
        )
        checkpoint, checkpoint_sha, base_sha, completed = validate_rolling_checkpoint(
            CHECKPOINT, manifest, manifest_sha, triples
        )
        if (checkpoint_sha != CHECKPOINT_SHA
                or sorted(set(range(91, 175)) - set(completed)) != [173]
                or acceptance["proof_manifest_sha256"] != manifest_sha):
            raise ValueError("original completed scope differs")
        implementation = sources()
        write(args.output / "start.json", {
            "started_utc": datetime.now(UTC).isoformat(), "case_index": 173,
            "implementation": implementation, "acceptance_sha256": ACCEPTANCE_SHA,
            "checkpoint_sha256": checkpoint_sha, "proof_manifest_sha256": manifest_sha,
            "resource_limits": {"cpu": 6, "nice": 19, "address_space_bytes": 1024**3},
        })
        result = audit_triple(triples[172])
        if result != audit_row_from_manifest(triples[172][0]):
            raise ValueError("last-case result differs from exact manifest row")
        if sources() != implementation:
            raise ValueError("implementation changed during single-case audit")
        case_sha = write(args.output / "triple-173.json", {
            "schema": "connectplay-novel-cached-single-case-audit-v1",
            "verified": True, "triple_index": 173, "result": result,
            "proof_manifest_sha256": manifest_sha,
            "case_proof_sha256": triples[172][0]["proof_file_sha256"],
            "implementation": implementation, "acceptance_sha256": ACCEPTANCE_SHA,
            "cache_stats": cache_stats(), "elapsed_seconds": time.monotonic() - started,
        })
        completed[173] = result
        rows = [audit_row_from_manifest(task[0]) for task in paired]
        rows += [audit_row_from_manifest(task[0]) for task in triples[:90]]
        rows += [completed[index] for index in range(91, 175)]
        expected = [audit_row_from_manifest(case) for case in manifest["cases"]]
        if len(rows) != 235 or {row["name"] for row in rows} != {row["name"] for row in expected}:
            raise ValueError("terminal case scope differs")
        by_name = {row["name"]: row for row in rows}
        if any(by_name[row["name"]] != row for row in expected):
            raise ValueError("terminal case result differs")
        audit = {
            "schema": "connectplay-novel-mixed-validator-terminal-audit-v1",
            "verified": True, "proof_manifest_sha256": manifest_sha,
            "original_checkpoint_sha256": checkpoint_sha,
            "original_checkpoint_file": str(CHECKPOINT.relative_to(ROOT)),
            "base_checkpoint_sha256": base_sha,
            "original_completed_cases": 234,
            "supplemental_case_file": "triple-173.json",
            "supplemental_case_sha256": case_sha,
            "supplemental_validator_acceptance_sha256": ACCEPTANCE_SHA,
            "implementation": implementation, "dependencies": dependencies,
            "audited_cases": 235, "cases": expected,
            "status_counts": dict(Counter(row["status"] for row in rows)),
            "domain_counts": dict(Counter(row["domain"] for row in rows)),
            "boundary": "Closes the 235-case novel structural screen using 234 original "
                        "audits and one separately accepted exact incidence validator. "
                        "Structural SAT is not LocalGame safety; G7 remains unresolved.",
        }
        final["audit_sha256"] = write(args.output / "audit.json", audit)
        final["status"] = "complete"
    except BaseException as error:
        final["error"] = type(error).__name__ + ":" + str(error)
        raise
    finally:
        final["finished_utc"] = datetime.now(UTC).isoformat()
        final["elapsed_seconds"] = time.monotonic() - started
        write(args.output / "lifecycle.json", final)
        print(json.dumps(final), flush=True)


if __name__ == "__main__":
    main()
