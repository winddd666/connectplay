#!/usr/bin/env python3
"""Build the append-only V9-r2 continuity snapshot and verify every frozen file."""

from __future__ import annotations

import gzip
import hashlib
import json
import os
from pathlib import Path
import shlex
import subprocess
from datetime import datetime, timezone


ROOT = Path(__file__).resolve().parents[1]
PREFIX = ROOT / "certificates/defense-goal-runtime-v1/continuity-prefix-manifest-20260906T1922Z-v9-r2.json"
COMPANION = ROOT / "docs/DEFENSE_GOAL_EMERGENCY_COMPANION_20260907_V9_R2.md"
MAIN = ROOT / "certificates/defense-goal-runtime-v1/autonomous-continuity-deployment-20260906-v9-r2.json"


def rel(path: Path) -> str:
    return path.resolve().relative_to(ROOT).as_posix()


def digest(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as stream:
        for block in iter(lambda: stream.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest()


def item(path: Path, expected: str | None = None) -> dict:
    if not path.is_file():
        raise RuntimeError(f"missing regular file: {path}")
    got = digest(path)
    if expected is not None and got != expected:
        raise RuntimeError(f"hash mismatch: {path}: {got} != {expected}")
    return {"path": rel(path), "sha256": got, "size_bytes": path.stat().st_size}


def json_load(path: Path) -> dict:
    with path.open("r", encoding="utf-8") as stream:
        return json.load(stream)


def write_exclusive(path: Path, data: bytes) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    fd = os.open(path, os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
    try:
        with os.fdopen(fd, "wb") as stream:
            stream.write(data)
            stream.flush()
            os.fsync(stream.fileno())
    except BaseException:
        raise


def canonical_bytes(value: object) -> bytes:
    return (json.dumps(value, indent=2, sort_keys=True) + "\n").encode()


def verify_paired_collection() -> tuple[dict, list[dict]]:
    manifest_path = ROOT / "certificates/defense-paired-safe-transport-v1/raw1410-fresh-exact24-v1/sealed-collection-final1447-r1/manifest.json"
    manifest = json_load(manifest_path)
    if manifest.get("file_count") != 513 or len(manifest.get("files", [])) != 513:
        raise RuntimeError("paired sealed collection is not the expected 513-file collection")
    frozen = []
    total = 0
    post_seal_changes = []
    for source in manifest["files"]:
        p = ROOT / source["path"]
        frozen_item = item(p)
        if frozen_item["sha256"] != source["sha256"] or frozen_item["size_bytes"] != source["bytes"]:
            post_seal_changes.append({
                "path": source["path"],
                "sealed_sha256": source["sha256"],
                "sealed_size_bytes": source["bytes"],
                "current_sha256": frozen_item["sha256"],
                "current_size_bytes": frozen_item["size_bytes"],
            })
        total += frozen_item["size_bytes"]
        frozen.append(frozen_item)
    expected_change = [{
        "path": "docs/DEFENSE_PAIRED_RAW1410_EXACT24_FINAL_V1.md",
        "sealed_sha256": "eb6d35f478d2a45f18ba8c51170e9cb4c8c3363926bbb54da4d2cb9bdaaa6937",
        "sealed_size_bytes": 1757,
        "current_sha256": "ec40c5017b50f8e5d5dab80bd6efcc60d66ee60f2be55c32158ac56bcb85c4f9",
        "current_size_bytes": 2311,
    }]
    if post_seal_changes != expected_change:
        raise RuntimeError(f"unexpected paired sealed-collection source changes: {post_seal_changes}")
    final = manifest["final"]
    expected = {
        "library_sha256": "e0c2246c33c33642bf04e28d3fba298c4ce3e1517cea51d29998a6933b0a9ba7",
        "job_sha256": "9c9a09313b03f5f7746e1ca6beb3a59ad3ac3d77515cefbfabef0e0d3a3ff847",
        "summary_sha256": "f487c52fcc1d5826fc35d92e73d8b36d93aab9f85fa8cb9b0ed96ad741b29f51",
        "audit_sha256": "cef539f408df961b52354dc7d5998ab8d3707aed09fce3e3228234092d9d65db",
    }
    if any(final.get(k) != v for k, v in expected.items()):
        raise RuntimeError("paired final1447 terminal hashes differ from reviewed values")
    if final.get("type_count") != 1447 or final.get("sat") != 0:
        raise RuntimeError("paired final1447 is not the reviewed zero-SAT closure")
    frontier = manifest["paired_61_frontier"]
    if frontier != {"sat": 0, "unsat": 61, "without_new404_clause": 33, "with_new404_clause_conditional": 28}:
        raise RuntimeError(f"paired dependency split mismatch: {frontier}")
    return {
        "manifest": item(manifest_path, "84107e195a17b1c9c0c2b97edfd0fd6e5ac3f61e98b5ef98b64e322761a195f2"),
        "current_files_hashed": len(frozen),
        "current_total_bytes": total,
        "sealed_entries_still_exact": len(frozen) - len(post_seal_changes),
        "post_seal_append_only_document_changes": post_seal_changes,
        "sealed_manifest_declared_file_count": manifest["file_count"],
        "sealed_manifest_declared_total_bytes": manifest["total_bytes"],
        "base_frontier": manifest["base_frontier"],
        "exact_totals": manifest["exact_totals"],
        "final": final,
        "paired_61_frontier": frontier,
        "accepted_structural_unsat_after_full404_acceptance": {
            "total": 61,
            "without_new404_dependency": 33,
            "with_new404_dependency_now_accepted": 28,
            "status": "61_of_61_accepted_structural_UNSAT",
        },
        "dependency_boundary": manifest["boundary"],
        "stop_reason": manifest["stop_reason"],
    }, frozen


def verify_full404() -> tuple[dict, list[dict]]:
    audit_root = ROOT / "certificates/defense-paired-safe-transport-v1/full-cold-audit-local-v3"
    audit_path = audit_root / "audit.json"
    checkpoint_path = audit_root / "checkpoint-manifest.json"
    audit = json_load(audit_path)
    checkpoint = json_load(checkpoint_path)
    audit_sha = digest(audit_path)
    checkpoint_sha = digest(checkpoint_path)
    if audit_sha != "e388a33f0f3af65315bdebbcbfb24e5647abd32bb3448d3b4ac0b17f819391e6":
        raise RuntimeError(f"full404 terminal audit hash mismatch: {audit_sha}")
    if not audit.get("verified") or not audit.get("full_forcing_library_cold_audit_complete"):
        raise RuntimeError("full404 terminal audit is not verified/complete")
    if audit.get("retained_types") != 404 or audit.get("checkpoint_manifest_sha256") != checkpoint_sha:
        raise RuntimeError("full404 audit/checkpoint identity mismatch")
    frozen = []
    for family, expected_count in (("minimization", 405), ("retained", 404)):
        rows = checkpoint.get(family, [])
        if len(rows) != expected_count:
            raise RuntimeError(f"full404 {family} checkpoint count mismatch")
        for index, source in enumerate(rows):
            expected_name = (f"minimize-{index:03d}.json.gz" if family == "minimization" else f"retained-{index:03d}.json.gz")
            if Path(source["path"]).name != expected_name:
                raise RuntimeError(f"non-contiguous full404 {family} checkpoint at {index}")
            frozen.append(item(audit_root / source["path"], source["sha256"]))
    acceptance_path = ROOT / "certificates/defense-paired-safe-transport-v1/full-cold-audit-final-acceptance-v1/acceptance.json"
    acceptance = json_load(acceptance_path)
    if not acceptance.get("verified") or acceptance.get("audit", {}).get("sha256") != audit_sha:
        raise RuntimeError("full404 final acceptance does not bind the terminal audit")
    if acceptance.get("checkpoint_files_verified", {}).get("total") != 809:
        raise RuntimeError("full404 final acceptance checkpoint accounting mismatch")
    return {
        "status": "complete_and_finally_accepted",
        "audit": item(audit_path),
        "checkpoint_manifest": item(checkpoint_path),
        "checkpoint_prefix": {"contiguous": True, "minimization": 405, "retained": 404, "total": 809},
        "acceptance": item(acceptance_path),
        "acceptance_summary": {
            "verified": True,
            "checkpoint_files_verified": acceptance["checkpoint_files_verified"],
            "tamper_rejections": acceptance["tamper_rejections"],
            "independently_rebuilt": acceptance["independently_rebuilt"],
            "boundary": acceptance["boundary"],
        },
    }, frozen


def verify_full785() -> dict:
    base = ROOT / "certificates/defense-four-batch-forcing-incremental-v1/full-union-repair-v1/run-local-r2"
    rows = []
    index = 0
    while True:
        result = base / "results" / f"{index:03d}.json.gz"
        audit = base / "audits" / f"{index:03d}.json"
        lifecycle = base / "lifecycles" / f"{index:03d}.json"
        if not (result.is_file() and audit.is_file() and lifecycle.is_file()):
            break
        result_item, audit_item, lifecycle_item = item(result), item(audit), item(lifecycle)
        audit_json, lifecycle_json = json_load(audit), json_load(lifecycle)
        if not audit_json.get("verified"):
            raise RuntimeError(f"full785 audit {index} is not verified")
        if audit_json.get("proof_sha256") != result_item["sha256"]:
            raise RuntimeError(f"full785 audit {index} does not bind result")
        if lifecycle_json.get("task_index") != index:
            raise RuntimeError(f"full785 lifecycle index mismatch at {index}")
        if lifecycle_json.get("proof_sha256") != result_item["sha256"]:
            raise RuntimeError(f"full785 lifecycle {index} does not bind result")
        if lifecycle_json.get("audit_sha256") != audit_item["sha256"]:
            raise RuntimeError(f"full785 lifecycle {index} does not bind audit")
        rows.append({"task_index": index, "result": result_item, "audit": audit_item, "lifecycle": lifecycle_item, "status": lifecycle_json.get("status")})
        index += 1
    if not rows:
        raise RuntimeError("full785 has no committed prefix")
    # Freeze only exact final filenames. Partial siblings and a running next task are excluded.
    return {
        "contiguous": True,
        "count": len(rows),
        "index_range": [0, len(rows) - 1],
        "items": rows,
        "boundary": "A task is committed only when result, independently verified audit, and lifecycle exist and bind one another. Partial files and the next running task are excluded.",
    }


def remote_observation() -> dict:
    py = r'''
import datetime, hashlib, json, os, shutil
from pathlib import Path
run=Path('/home/amax/xzq/connectplay-ecp11-pairing128-run-r2')
dep=Path('/home/amax/xzq/connectplay-ecp11-pairing128-r2')
pids=[2607544,2607551,2607557,2607558,2607559,2607560]
def sha(p):
 h=hashlib.sha256(); h.update(Path(p).read_bytes()); return h.hexdigest()
def proc(pid):
 p=Path('/proc')/str(pid)
 if not p.exists(): return {'pid':pid,'live':False}
 stat=(p/'stat').read_text().split(); status=(p/'status').read_text().splitlines()
 kv={x.split(':',1)[0]:x.split(':',1)[1].strip() for x in status if ':' in x}
 cmd=(p/'cmdline').read_bytes().replace(b'\0',b' ').decode().strip()
 limits=(p/'limits').read_text().splitlines()
 address=[x for x in limits if x.startswith('Max address space')][0].split()
 return {'pid':pid,'live':True,'ppid':int(stat[3]),'pgrp':int(stat[4]),'start_ticks':int(stat[21]),'nice':int(stat[18]),'last_processor':int(stat[38]),'allowed_cpus':kv['Cpus_allowed_list'],'cwd':os.readlink(p/'cwd'),'exe':os.readlink(p/'exe'),'cmdline':cmd,'address_space_soft':address[-3],'address_space_hard':address[-2]}
mem={x.split(':')[0]:int(x.split()[1])*1024 for x in Path('/proc/meminfo').read_text().splitlines()}
st=shutil.disk_usage('/home/amax/xzq')
files={}
for name in ['preflight.json','guardian-events.jsonl','guardian-ready.json','controller-ready.json','registrations.jsonl','controller-heartbeats.jsonl','events.jsonl']:
 p=run/name
 if p.is_file(): files[name]={'sha256':sha(p),'size_bytes':p.stat().st_size}
r1run=Path('/home/amax/xzq/connectplay-ecp11-pairing128-run-r1')
print(json.dumps({'observed_utc':datetime.datetime.now(datetime.timezone.utc).isoformat(),'host':os.uname().nodename,'memory_available_bytes':mem['MemAvailable'],'disk_available_bytes':st.free,'deployment_manifest_sha256':sha(dep/'manifest.json'),'python':{'path':'/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12','sha256':sha('/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12')},'processes':[proc(x) for x in pids],'run_files':files,'first_attempt_r1':{'deployment_exists':Path('/home/amax/xzq/connectplay-ecp11-pairing128-r1').is_dir(),'run_root_exists':r1run.is_dir(),'run_root_entries':sorted(x.name for x in r1run.iterdir()) if r1run.is_dir() else None,'conclusion':'fail_closed_zero_lanes_due_to_system_python_3_8_datetime_UTC_import'},'hard_cutoffs_utc':{'guardian_term':'2026-09-06T22:07:55Z','final_kill':'2026-09-06T22:08:00Z'}},sort_keys=True))
'''
    command = "/home/amax/.local/share/uv/python/cpython-3.12.13-linux-x86_64-gnu/bin/python3.12 -c " + shlex.quote(py)
    run = subprocess.run(["ssh", "-o", "BatchMode=yes", "-o", "ConnectTimeout=8", "amax77", command], cwd=ROOT, text=True, capture_output=True, timeout=20)
    if run.returncode:
        raise RuntimeError(f"remote observation failed: {run.stderr}")
    result = json.loads(run.stdout)
    if result["deployment_manifest_sha256"] != "7c8db8efb8fcbaadb5a80e2458cfcdcc87d0a546c45d558d5ec51ddf22e3ee79":
        raise RuntimeError("remote ECP deployment identity mismatch")
    if result["python"]["sha256"] != "d778d0b551287fb5f06c4464f78b616c086f8d42e94d8cfc209b12324cf937a1":
        raise RuntimeError("remote Python identity mismatch")
    if result["memory_available_bytes"] < 128 * 1024**3 or result["disk_available_bytes"] < 100 * 1024**3:
        raise RuntimeError("remote ECP resource floors no longer hold")
    expected = {
        2607544: (1, 2607544, "6", "unlimited", "unlimited"),
        2607551: (1, 2607550, "0", "unlimited", "unlimited"),
        2607557: (2607544, 2607557, "2", "206158430208", "206158430208"),
        2607558: (2607544, 2607558, "3", "206158430208", "206158430208"),
        2607559: (2607544, 2607559, "4", "206158430208", "206158430208"),
        2607560: (2607544, 2607560, "15", "206158430208", "206158430208"),
    }
    for proc in result["processes"]:
        if not proc["live"]:
            raise RuntimeError(f"expected ECP process not live: {proc['pid']}")
        ppid, pgrp, cpus, soft, hard = expected[proc["pid"]]
        if (proc["ppid"], proc["pgrp"], proc["allowed_cpus"], proc["address_space_soft"], proc["address_space_hard"], proc["nice"]) != (ppid, pgrp, cpus, soft, hard, 19):
            raise RuntimeError(f"ECP process envelope mismatch: {proc}")
    if result["first_attempt_r1"]["run_root_entries"] != []:
        raise RuntimeError("first r1 ECP attempt is no longer an empty fail-closed run root")
    return result


def local_service_observation(unit: str, expected_cpu: str = "3") -> dict:
    run = subprocess.run(["systemctl", "--user", "show", unit, "--property=ActiveState,SubState,MainPID,Result,ExecMainStatus"], cwd=ROOT, text=True, capture_output=True, timeout=10)
    values = dict(line.split("=", 1) for line in run.stdout.splitlines() if "=" in line)
    if run.returncode or values.get("ActiveState") != "active" or values.get("SubState") != "running":
        raise RuntimeError(f"watcher v3 service not active: {values}, {run.stderr}")
    pid = int(values["MainPID"])
    stat = (Path("/proc") / str(pid) / "stat").read_text().split()
    status_lines = (Path("/proc") / str(pid) / "status").read_text().splitlines()
    status = {x.split(":", 1)[0]: x.split(":", 1)[1].strip() for x in status_lines if ":" in x}
    result = {"unit": unit, **values, "pid": pid, "ppid": int(stat[3]), "pgrp": int(stat[4]), "start_ticks": int(stat[21]), "nice": int(stat[18]), "allowed_cpus": status["Cpus_allowed_list"]}
    if result["nice"] != 19 or result["allowed_cpus"] != expected_cpu:
        raise RuntimeError(f"unexpected service resource envelope: {result}")
    return result


def main() -> None:
    for output in (PREFIX, COMPANION, MAIN):
        if output.exists():
            raise RuntimeError(f"refusing to overwrite V9 artifact: {output}")
    recorded = datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")
    paired_summary, paired_files = verify_paired_collection()
    full404_summary, full404_files = verify_full404()
    full785 = verify_full785()
    remote = remote_observation()
    watcher_service = local_service_observation("connectplay-ecp11-amax77-readonly-watcher-v3.service")
    sampler_service = local_service_observation("connectplay-ecp11-proc-progress-v1.service")

    watcher_snapshots = sorted((ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3/live-v3/snapshots").glob("snapshot-*.json"))
    latest_snapshot = watcher_snapshots[-1]
    latest_json = json_load(latest_snapshot)
    if latest_json.get("pending_count", sum(1 for x in latest_json.get("files", {}).values() if x.get("pending"))) != 0:
        raise RuntimeError("latest watcher snapshot has pending files")

    critical_paths = [
        ROOT / "tools/build_defense_continuity_v9_r2.py",
        ROOT / "docs/DEFENSE_GOAL_RESULTS_20260906.md",
        ROOT / "docs/DEFENSE_GOAL_RECOVERY_20260906.md",
        ROOT / "docs/DEFENSE_STRIP_UNSPLIT_EDGE_COUPLED_V1.md",
        ROOT / "certificates/defense-goal-runtime-v1/continuity-prefix-manifest-20260906T1912Z-v9.json",
        ROOT / "docs/DEFENSE_GOAL_EMERGENCY_COMPANION_20260907_V9.md",
        ROOT / "certificates/defense-goal-runtime-v1/autonomous-continuity-deployment-20260906-v9.json",
        ROOT / "certificates/defense-goal-runtime-v1/autonomous-continuity-v9-amax77-transfer-receipt.json",
        ROOT / "certificates/defense-goal-runtime-v1/autonomous-continuity-deployment-20260906-v8.json",
        ROOT / "certificates/defense-paired-safe-transport-v1/raw1410-fresh-exact24-v1/final1447-r1/README.md",
        ROOT / "certificates/defense-paired-safe-transport-v1/full-cold-audit-final-acceptance-deployment-v1.json",
        ROOT / "certificates/defense-paired-safe-transport-v1/full-cold-audit-final-acceptance-v1.log",
        ROOT / "certificates/defense-paired-safe-transport-v1/full-cold-audit-final-acceptance-supervisor.log",
        ROOT / "certificates/defense-paired-safe-transport-v1/full404-final-acceptance-collection-v1.json",
        ROOT / "certificates/defense-paired-safe-transport-v1/full404-systemd-preflight-v8-acceptance.json",
        ROOT / "certificates/defense-paired-safe-transport-v1/full404-systemd-acceptance-watchdog-v1.log",
        ROOT / "certificates/defense-four-batch-forcing-incremental-v1/full-union-repair-v1/run-local-r2/acceptance-v2.json",
        ROOT / "certificates/defense-four-batch-forcing-incremental-v1/full-union-repair-v1/run-local-r2/launch.json",
        ROOT / "certificates/defense-strip-edge-coupled-v1/deployment-amax77-r5-readiness-v1.json",
        ROOT / "certificates/defense-strip-edge-coupled-v1/deployment-amax77-r6/manifest.json",
        ROOT / "certificates/defense-strip-edge-coupled-v1/deployment-amax77-r6-audit-v1.json",
        ROOT / "certificates/defense-strip-edge-coupled-v1/deployment-amax77-r6-receipt-v1.json",
        ROOT / "tools/watch_ecp11_amax_readonly_v3.py",
        ROOT / "tools/audit_ecp11_amax_readonly_watcher_v3.py",
        ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3/acceptance/acceptance-v3.json",
        ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3/acceptance/safety-audit-v3.json",
        ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3/deployment-v3.json",
        ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/acceptance/acceptance-v1.json",
        ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/deployment-v1.json",
        ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/progress-milestone-v1.json",
        latest_snapshot,
    ]
    # The deployment manifest authenticates every r6 file; verify and inventory them here too.
    r6_manifest = json_load(ROOT / "certificates/defense-strip-edge-coupled-v1/deployment-amax77-r6/manifest.json")
    r6_files = []
    for name, expected_sha in sorted(r6_manifest["files"].items()):
        p = ROOT / "certificates/defense-strip-edge-coupled-v1/deployment-amax77-r6" / name
        r6_files.append(item(p, expected_sha))

    # Deduplicate while keeping the first occurrence.
    critical = []
    seen = set()
    for p in critical_paths:
        entry = item(p)
        if entry["path"] not in seen:
            seen.add(entry["path"])
            critical.append(entry)

    prefix = {
        "schema": "connectplay-defense-continuity-prefix-manifest-v9-r2",
        "recorded_utc": recorded,
        "semantics": "Immutable SHA-256 inventory of completed atomic evidence visible at one instant. Every listed local file was read and hashed by this builder; mutable partial files are excluded.",
        "paired_final1447_sealed_collection": {"summary": paired_summary, "files": paired_files},
        "full404_complete_checkpoint_inventory": {"summary": full404_summary, "items": full404_files},
        "full785_committed_triplets": full785,
        "ecp_r6_deployment_files": r6_files,
        "critical_recovery_and_live_evidence": critical,
        "boundary": "Paired 0/61 closes the paired frontier: 33 structural UNSAT conclusions are independent of new404 and the 28 that depend on new404 are accepted because the separate full404 final acceptance is present and verified. This remains a scoped structural result, not the global G7 theorem. Full785 remains a committed prefix, and ECP is a live bounded search rather than a mathematical conclusion.",
    }
    write_exclusive(PREFIX, canonical_bytes(prefix))
    prefix_item = item(PREFIX)

    companion_text = f"""# Defense goal emergency companion V9-r2

Recorded UTC: `{recorded}`

This append-only V9-r2 companion supersedes the initial V9 for recovery. V8 and the initial V9 remain unchanged. The initial V9 was valid at its creation instant, but an authorized ECP sampler documentation append landed immediately after transfer and made its live-document hashes stale. The machine-readable V9-r2 prefix is `{prefix_item['path']}` with SHA-256 `{prefix_item['sha256']}`.

## Proven and audited state

- Paired final1447: the complete 61-task paired frontier is 0 SAT / 61 accepted structural UNSAT. Of these, 33 do not use a new404 clause and 28 do. The latter are now accepted because the separate full404 final acceptance completed; the promotion collection SHA-256 is `f79d39a2e450ef6ca5dbb9cbe497f4130299eb3ca760525af636d2e17efbec17`. This is still scoped structural UNSAT rather than a global G7 result. The sealed 513-file collection manifest has SHA-256 `84107e195a17b1c9c0c2b97edfd0fd6e5ac3f61e98b5ef98b64e322761a195f2`. Its one documentation source was append-only updated after sealing; V9 records both hashes and independently hashes all 513 current paths, while the other 512 still match exactly.
- Paired exact feedback: 37/37 fresh models were exact24 unsafe, yielding 37 distinct new incidence types, 4,078 attack DAG states, 337 single-deletion defender certificates, and 148 tamper rejections. The final library SHA-256 is `e0c2246c33c33642bf04e28d3fba298c4ce3e1517cea51d29998a6933b0a9ba7`.
- Full404: the terminal cold audit SHA-256 is `e388a33f0f3af65315bdebbcbfb24e5647abd32bb3448d3b4ac0b17f819391e6`; it binds 405 minimization and 404 retained checkpoints. Final acceptance SHA-256 is `{full404_summary['acceptance']['sha256']}` and independently accounts for all 809 checkpoints.
- Full785: the latest committed contiguous prefix at this snapshot is 0..{full785['index_range'][1]} ({full785['count']} triplets). A triplet is included only when result, verified audit, and lifecycle mutually bind. The next task and all `.partial-*` files are outside this snapshot.

## ECP r6 / root-r2 live search

- Remote deployment `/home/amax/xzq/connectplay-ecp11-pairing128-r2` has manifest SHA-256 `7c8db8efb8fcbaadb5a80e2458cfcdcc87d0a546c45d558d5ec51ddf22e3ee79`; output root is `/home/amax/xzq/connectplay-ecp11-pairing128-run-r2`.
- Controller, guardian, and four lanes were identity-checked live at `{remote['observed_utc']}`. Lanes are on logical CPUs 2, 3, 4, and 15, all nice 19, each with a 192 GiB address-space limit. Control processes are on CPUs 6 and 0. Guardian termination begins at 22:07:55Z and exact registered processes receive the final kill by 22:08:00Z.
- At observation, MemAvailable was {remote['memory_available_bytes']} bytes and disk available under `/home/amax/xzq` was {remote['disk_available_bytes']} bytes, above the 128 GiB and 100 GiB floors.
- Read-only watcher v3 is active locally and snapshots only the two exact r2 roots. Latest frozen snapshot: `{rel(latest_snapshot)}`, SHA-256 `{digest(latest_snapshot)}`.
- The independent read-only proc sampler binds exact lane PID/start_ticks and records `/proc` progress every 120 seconds. Acceptance/deployment SHA-256 values are `f2f58a345e86a0fb326f04bb252686eaec9d244f96e11ab4c6bd932655a65d86` and `82c59ee1eb9280959ebc095d27e069753c55780f1b064f40af8dd55bd0213614`; the first milestone SHA-256 is `8032ae2f44e6d066c44676e37bada3abef45df687e49dd33fd15147657beb702`. These are resource/progress observations, not mathematical results.
- The first root-r1 launch failed closed with zero lanes because `/usr/bin/python3` was Python 3.8 and could not import `datetime.UTC`. Its run root remains empty. Root-r2 binds Python 3.12.13 at the exact path and SHA recorded in the machine-readable manifest.

## Recovery

Verify the V9 prefix and all referenced files with:

```sh
cd /home/xzq/projects/connectplay
python3 tools/build_defense_continuity_v9_r2.py --verify
```

The global G7 objective remains open. Exact24 unsafe is an attack certificate for a local model; structural SAT survival and ECP search progress are not defense proofs. Unknown remains unknown.
"""
    write_exclusive(COMPANION, companion_text.encode())
    companion_item = item(COMPANION)

    main_manifest = {
        "schema": "connectplay-defense-autonomous-continuity-deployment-v9-r2",
        "recorded_utc": recorded,
        "purpose": "Append-only dual-machine continuity snapshot after paired final1447 closure, full404 terminal acceptance, full785 prefix advancement, successful ECP r6 launch, and deployment of the exact-identity proc sampler.",
        "supersedes_without_modifying": {
            "initial_v9": item(ROOT / "certificates/defense-goal-runtime-v1/autonomous-continuity-deployment-20260906-v9.json"),
            "v8": item(ROOT / "certificates/defense-goal-runtime-v1/autonomous-continuity-deployment-20260906-v8.json"),
            "reason": "Authorized ECP proc-sampler documentation was appended after initial V9 transfer, so V9-r2 re-freezes the final shared documents and sampler artifacts. Prior snapshots remain immutable.",
        },
        "immutable_payload": {"prefix": prefix_item, "companion": companion_item},
        "paired_final1447": paired_summary,
        "full404": full404_summary,
        "full785_committed_prefix": {k: full785[k] for k in ("contiguous", "count", "index_range", "boundary")},
        "ecp_r6": {
            "local_manifest_sha256": "7c8db8efb8fcbaadb5a80e2458cfcdcc87d0a546c45d558d5ec51ddf22e3ee79",
            "local_exact_tree_audit_sha256": "a0f58f46356be930aabd3f37101872e12e81150a3fd2fd659cf6a873b9aec00e",
            "remote": remote,
            "watcher_v3": {"service_observation": watcher_service, "latest_snapshot": item(latest_snapshot), "acceptance": item(ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-readonly-watcher-v3/acceptance/acceptance-v3.json")},
            "proc_progress_sampler": {
                "acceptance": item(ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/acceptance/acceptance-v1.json", "f2f58a345e86a0fb326f04bb252686eaec9d244f96e11ab4c6bd932655a65d86"),
                "deployment": item(ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/deployment-v1.json", "82c59ee1eb9280959ebc095d27e069753c55780f1b064f40af8dd55bd0213614"),
                "first_milestone": item(ROOT / "certificates/defense-strip-edge-coupled-v1/amax77-proc-progress-v1/progress-milestone-v1.json", "8032ae2f44e6d066c44676e37bada3abef45df687e49dd33fd15147657beb702"),
                "service_observation": sampler_service,
                "boundary": "Read-only exact PID/start_ticks resource and output-metadata sampling; no mathematical conclusion.",
            },
            "status": "running_under_guarded_resource_envelope",
            "mathematical_boundary": "Live search only; no ECP mathematical conclusion is asserted by this snapshot.",
        },
        "authorization_boundary": {
            "host": "amax77",
            "remote_root_prefix": "/home/amax/xzq",
            "no_delete_or_overwrite": True,
            "nice": 19,
            "minimum_mem_available_bytes": 137438953472,
            "minimum_disk_available_bytes": 107374182400,
            "hard_stop_utc": "2026-09-06T22:08:00Z",
        },
        "global_boundary": "Global G7 remains open. Unknown is not a conclusion. Paired closure and full404 acceptance have their stated scoped meanings; full785 is incomplete and ECP is live.",
    }
    write_exclusive(MAIN, canonical_bytes(main_manifest))

    # Cold verification of all frozen references and the two cross-file bindings.
    loaded_prefix = json_load(PREFIX)
    references = []
    references.extend(loaded_prefix["paired_final1447_sealed_collection"]["files"])
    references.append(loaded_prefix["paired_final1447_sealed_collection"]["summary"]["manifest"])
    references.extend(loaded_prefix["full404_complete_checkpoint_inventory"]["items"])
    references.extend([loaded_prefix["full404_complete_checkpoint_inventory"]["summary"]["audit"], loaded_prefix["full404_complete_checkpoint_inventory"]["summary"]["checkpoint_manifest"], loaded_prefix["full404_complete_checkpoint_inventory"]["summary"]["acceptance"]])
    for row in loaded_prefix["full785_committed_triplets"]["items"]:
        references.extend([row["result"], row["audit"], row["lifecycle"]])
    references.extend(loaded_prefix["ecp_r6_deployment_files"])
    references.extend(loaded_prefix["critical_recovery_and_live_evidence"])
    for frozen in references:
        checked = item(ROOT / frozen["path"], frozen["sha256"])
        if checked["size_bytes"] != frozen["size_bytes"]:
            raise RuntimeError(f"cold verification size mismatch: {frozen['path']}")
    loaded_main = json_load(MAIN)
    item(PREFIX, loaded_main["immutable_payload"]["prefix"]["sha256"])
    item(COMPANION, loaded_main["immutable_payload"]["companion"]["sha256"])
    print(json.dumps({"prefix": item(PREFIX), "companion": item(COMPANION), "manifest": item(MAIN), "full785_last_committed": full785["index_range"][1], "full404_acceptance": full404_summary["acceptance"], "paired_current_files_hashed": len(paired_files), "paired_sealed_entries_still_exact": paired_summary["sealed_entries_still_exact"], "full404_checkpoints_verified": len(full404_files), "total_references_cold_verified": len(references)}, sort_keys=True))


def verify_existing() -> None:
    prefix = json_load(PREFIX)
    main_manifest = json_load(MAIN)
    refs = []
    refs.extend(prefix["paired_final1447_sealed_collection"]["files"])
    refs.append(prefix["paired_final1447_sealed_collection"]["summary"]["manifest"])
    refs.extend(prefix["full404_complete_checkpoint_inventory"]["items"])
    summary = prefix["full404_complete_checkpoint_inventory"]["summary"]
    refs.extend([summary["audit"], summary["checkpoint_manifest"], summary["acceptance"]])
    for row in prefix["full785_committed_triplets"]["items"]:
        refs.extend([row["result"], row["audit"], row["lifecycle"]])
    refs.extend(prefix["ecp_r6_deployment_files"])
    refs.extend(prefix["critical_recovery_and_live_evidence"])
    for frozen in refs:
        checked = item(ROOT / frozen["path"], frozen["sha256"])
        if checked["size_bytes"] != frozen["size_bytes"]:
            raise RuntimeError(f"size mismatch: {frozen['path']}")
    item(PREFIX, main_manifest["immutable_payload"]["prefix"]["sha256"])
    item(COMPANION, main_manifest["immutable_payload"]["companion"]["sha256"])
    print(json.dumps({"verified": True, "references": len(refs), "prefix": item(PREFIX), "companion": item(COMPANION), "manifest": item(MAIN)}, sort_keys=True))


if __name__ == "__main__":
    import sys
    if sys.argv[1:] == ["--verify"]:
        verify_existing()
    elif sys.argv[1:]:
        raise SystemExit("usage: build_defense_continuity_v9_r2.py [--verify]")
    else:
        main()
