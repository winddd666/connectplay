"""Build an immutable resume checkpoint from a stopped full-audit evidence tree."""

from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.immutable_records import read_record, write_record

PROOF_MANIFEST_SHA256 = "66637e5b7eca5af0ad8c10aa03cba5556aaeee420b1408c89a260d8ab6b625ec"
OLD_AUDITOR_SHA256 = "210ea4b2aa0c6315141e9ba81cb28207994b956c558422a11cf931be0eeade03"
OLD_SOURCE_ARCHIVE_SHA256 = "e009dd287d09d2bffba69c16b4ac18a510e4cfc5a6f3dd945f7741d6cc334149"
OLD_SOURCE_MANIFEST_SHA256 = "8c11f4877aedfa220b6118fb0181390fb3e6fcd95ecbc467b8ab62992f748985"
OLD_DEPLOYMENT_SHA256 = "dabd5f8835bcc3642d194dcf2864cedbc38b889c98b44595790f79db1dbe267d"
OLD_DEPLOYMENT_ACCEPTANCE_SHA256 = "43961c9f90d15e88f56c409af6357c46f936493e812d1ce484445e8a5d06bec4"
FINAL_AFFINITY_SHA256 = "a113bfa1ea22cfc9653da496e04da1059bc8020146057e7ef8a0b8700d52c8a3"
MEMORY_TRANSITION_SHA256 = "855d9ce9e2e758342fa24e1152a2ddd9d3d35bcc174a7db2c55c8aeb14bfd907"


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("evidence_root", type=Path)
    args = parser.parse_args()
    root = args.evidence_root.resolve(strict=True)
    output = root / "checkpoint.json"
    if output.exists():
        parser.error("checkpoint output must be new")
    run_root = root / "run-r4"
    guard_root = root / "memory-guard-r3"
    stdout_path = run_root / "auditor.stdout"
    stderr_path = run_root / "auditor.stderr"
    summary, summary_sha = read_record(run_root / "run-summary.json")
    preflight, _ = read_record(run_root / "preflight.json")
    migration, migration_sha = read_record(run_root / "affinity-migration-v2.json")
    if (
        summary.get("schema") != "connectplay-novel-full-audit-run-v3"
        or summary.get("stop_reason") != "soft_stop"
        or summary.get("direct_child_reaped") is not True
        or summary.get("source_unchanged") is not True
        or summary.get("successful") is not False
        or summary.get("audit_sha256") is not None
        or summary.get("assembled_manifest_sha256") != PROOF_MANIFEST_SHA256
        or summary.get("auditor_sha256") != OLD_AUDITOR_SHA256
        or summary.get("source_manifest_sha256") != OLD_SOURCE_MANIFEST_SHA256
        or summary.get("workers") != 12
        or preflight.get("schema") != "connectplay-novel-full-audit-preflight-v3"
        or migration_sha != FINAL_AFFINITY_SHA256
        or migration.get("schema") != "connectplay-novel-full-audit-affinity-migration-v2"
        or stderr_path.stat().st_size != 0
        or digest(root / "deployment.json") != OLD_DEPLOYMENT_SHA256
        or digest(root / "deployment-acceptance.json")
        != OLD_DEPLOYMENT_ACCEPTANCE_SHA256
        or digest(guard_root / "threshold-transition.json")
        != MEMORY_TRANSITION_SHA256
    ):
        raise ValueError("stopped full-audit evidence differs")
    paired_marks = []
    triple_marks = []
    for line in stdout_path.read_text().splitlines():
        row = json.loads(line)
        if set(row) == {"audited_paired"}:
            paired_marks.append(row["audited_paired"])
        elif set(row) == {"audited_triple"}:
            triple_marks.append(row["audited_triple"])
        else:
            raise ValueError("stopped full-audit stdout differs")
    if paired_marks != list(range(10, 61, 10)):
        raise ValueError("paired checkpoint prefix differs")
    triple_completed = triple_marks[-1] if triple_marks else 0
    if triple_marks != list(range(10, triple_completed + 1, 10)):
        raise ValueError("triple checkpoint prefix differs")
    guard_events = [json.loads(line) for line in (guard_root / "events.jsonl").read_text().splitlines()]
    if (
        not guard_events
        or guard_events[0].get("event") != "guard_started"
        or guard_events[0].get("memory_floor_bytes") != 128 * 1024**3
        or guard_events[-1].get("event") != "guard_finished_without_signal"
    ):
        raise ValueError("memory guard completion differs")
    evidence_files = {
        str(path.relative_to(root)): digest(path)
        for path in sorted(item for item in root.rglob("*") if item.is_file())
    }
    checkpoint = {
        "schema": "connectplay-novel-full-audit-prefix-checkpoint-v1",
        "proof_manifest_sha256": PROOF_MANIFEST_SHA256,
        "old_auditor_sha256": OLD_AUDITOR_SHA256,
        "old_source_archive_sha256": OLD_SOURCE_ARCHIVE_SHA256,
        "old_source_manifest_sha256": OLD_SOURCE_MANIFEST_SHA256,
        "old_deployment_sha256": OLD_DEPLOYMENT_SHA256,
        "old_deployment_acceptance_sha256": OLD_DEPLOYMENT_ACCEPTANCE_SHA256,
        "run_summary_sha256": summary_sha,
        "affinity_migration_sha256": migration_sha,
        "memory_threshold_transition_sha256": MEMORY_TRANSITION_SHA256,
        "stdout_file": "run-r4/auditor.stdout",
        "stderr_file": "run-r4/auditor.stderr",
        "stderr_bytes": 0,
        "returncode": summary["returncode"],
        "stop_reason": summary["stop_reason"],
        "direct_child_reaped": summary["direct_child_reaped"],
        "source_unchanged": summary["source_unchanged"],
        "audit_sha256": summary["audit_sha256"],
        "paired_completed": 61,
        "triple_completed": triple_completed,
        "evidence_files": evidence_files,
        "boundary": "Progress records attest only the ordered prefix returned without "
        "error by the frozen original auditor. Work computed ahead of that prefix is not reused.",
    }
    checkpoint_sha = write_record(output, checkpoint)
    print(
        json.dumps(
            {
                "paired_completed": 61,
                "triple_completed": triple_completed,
                "evidence_files": len(evidence_files),
                "checkpoint_sha256": checkpoint_sha,
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
