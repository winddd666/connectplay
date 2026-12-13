"""Cold-audit one completed compact-DFPN diagonal-strip deployment."""

from __future__ import annotations

import argparse
import gzip
import hashlib
import json
import re
from datetime import UTC, datetime
from pathlib import Path

from connectplay.immutable_records import read_record, write_record
from connectplay.pairing_residual import FORMAT, replay_pairing_residual
from connectplay.strip_periodic import (
    reflect_x_mask,
    strip_targets_for_corners,
    verify_periodic_strip_coverage,
)

NATIVE_SHA256 = "2767ee091a7cfbe91aa7060ddd30d93a7390041c4493f6fb8de45db25ba6be82"
SOURCE_SHA256 = "28a8cf1de27e9431df05f2997c36653df453f9b7e990e3c234133d147b38acc7"
ACCEPTANCE_SHA256 = "22c686e616bfbeec3dc733f53eccd531e76c956a3e1904660258463abab73588"
A_CORNERS = frozenset(("upper_left", "lower_right"))
B_CORNERS = frozenset(("upper_right", "lower_left"))


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def verify_source_manifest(source_root: Path) -> tuple[str, dict[str, str]]:
    manifest_path = source_root / "source-manifest.json"
    manifest = json.loads(manifest_path.read_text())
    if not isinstance(manifest, dict) or not manifest:
        raise ValueError("compact source manifest is invalid")
    listed = set(manifest)
    actual = {
        path.relative_to(source_root).as_posix()
        for path in source_root.rglob("*")
        if path.is_file() and path != manifest_path
    }
    if listed != actual:
        raise ValueError("compact source manifest file set differs")
    for relative, expected in manifest.items():
        path = source_root / relative
        if (
            not isinstance(relative, str)
            or not isinstance(expected, str)
            or len(expected) != 64
            or not path.is_file()
            or digest(path) != expected
        ):
            raise ValueError("compact source manifest content differs")
    return digest(manifest_path), manifest


def runner_binds_deadline(runner: Path, label: str, value: datetime) -> bool:
    """Check the executable guard constant, independently of summary labels."""
    source = runner.read_text()
    numeric = re.compile(
        rf"{label}\s*=\s*datetime\(\s*{value.year}\s*,\s*{value.month}\s*,\s*"
        rf"{value.day}\s*,\s*{value.hour}\s*,\s*{value.minute}\s*,\s*"
        rf"tzinfo\s*=\s*UTC\s*\)\.timestamp\(\)"
    )
    iso = value.isoformat().replace("+00:00", "Z")
    from_iso = re.compile(
        rf"{label}\s*=\s*datetime\.fromisoformat\(\s*['\"]{re.escape(iso)}['\"]"
        rf"\.replace\(\s*['\"]Z['\"]\s*,\s*['\"]\+00:00['\"]\s*\)\s*\)"
        rf"\.timestamp\(\)"
    )
    return numeric.search(source) is not None or from_iso.search(source) is not None


def audit_case(
    root: Path,
    width: int,
    seed: int,
    seconds: int,
    source_manifest: dict[str, str],
    *,
    name: str | None = None,
    max_states: int = 1_000_000_000,
    pairing_nodes: int = 32,
) -> dict:
    if name is None:
        name = (
            f"strip-{width:02d}-diagonal-a-nodes{pairing_nodes:03d}-seed{seed:03d}"
        )
    directory = root / name
    config_path = directory / "config.json"
    result_path = directory / "result.json"
    config = json.loads(config_path.read_text())
    result = json.loads(result_path.read_text())
    lifecycle_path = root / f"{name}-lifecycle.json"
    lifecycle = json.loads(lifecycle_path.read_text())
    targets = strip_targets_for_corners(width, A_CORNERS)
    reflected_targets = strip_targets_for_corners(width, B_CORNERS)
    coverage = verify_periodic_strip_coverage(width, (A_CORNERS, B_CORNERS))
    target_sha = hashlib.sha256(
        json.dumps(list(targets), separators=(",", ":")).encode()
    ).hexdigest()
    native_path = directory / "native-output.json.gz"
    sources = config.get("sources")
    dynamic_result_fields = {
        "native_seconds",
        "native_exit_code",
        "native_output_sha256",
        "native_statistics",
        "replayed_states",
        "replay_seconds",
        "seconds",
        "peak_rss_kib",
        "finished_utc",
    }
    outcome_fields = {"status", "proof_checked", "full_g7_defense"}
    if (
        config.get("status") != "not_started"
        or not set(config) <= set(result)
        or not set(result) - set(config) <= dynamic_result_fields
        or any(
            result.get(key) != value
            for key, value in config.items()
            if key not in outcome_fields
        )
        or not isinstance(sources, dict)
        or any(source_manifest.get(path) != value for path, value in sources.items())
    ):
        raise ValueError("compact config/result binding differs")
    if (
        result.get("schema") != "connectplay-strip-diagonal-periodic-result-v1"
        or result.get("width") != width
        or result.get("height") != 4
        or result.get("size") != 4 * width
        or result.get("corner_class") != "diagonal"
        or result.get("solved_local_type") != "A"
        or result.get("local_corners") != sorted(A_CORNERS)
        or result.get("reflected_local_corners") != sorted(B_CORNERS)
        or result.get("corner_period") != [sorted(A_CORNERS), sorted(B_CORNERS)]
        or result.get("reflection_transport_checked") is not True
        or {reflect_x_mask(width, mask) for mask in targets}
        != set(reflected_targets)
        or result.get("targets") != list(targets)
        or result.get("reflected_targets") != list(reflected_targets)
        or result.get("targets_sha256") != target_sha
        or json.loads((directory / "geometric-coverage.json").read_text())
        != json.loads(json.dumps(coverage))
        or coverage.get("complete") is not True
        or result.get("native_sha256") != NATIVE_SHA256
        or result.get("native_source_sha256") != SOURCE_SHA256
        or result.get("max_states") != max_states
        or result.get("native_wall_seconds") != float(seconds)
        or result.get("pairing_nodes") != pairing_nodes
        or result.get("order_seed") != seed
        or result.get("native_output_sha256") != digest(native_path)
        or lifecycle.get("case") != name
        or lifecycle.get("exit_code") != 0
        or lifecycle.get("hard_timeout") is not False
        or lifecycle.get("resource_stopped") is not False
        or lifecycle.get("soft_deadline_stopped") is not False
        or lifecycle.get("hard_deadline_stopped") is not False
        or lifecycle.get("direct_child_reaped") is not True
        or lifecycle.get("result_sha256") != digest(result_path)
    ):
        raise ValueError("compact strip result binding differs")
    try:
        with gzip.open(native_path, "rt") as stream:
            native = json.load(stream)
    except (EOFError, gzip.BadGzipFile, json.JSONDecodeError):
        native = None
    status = result.get("status")
    replayed = 0
    if status in ("safe", "unsafe"):
        defender = status == "safe"
        if (
            native is None
            or native.get("algorithm") != "dfpn-pairing64-portfolio-v2"
            or native.get("order_seed") != seed
            or native.get("status") != status
            or native.get("certificate_format") != FORMAT
            or result.get("proof_checked") is not True
            or result.get("full_g7_defense") is not defender
        ):
            raise ValueError("compact terminal proof identity differs")
        certificate = {
            "format": FORMAT,
            "size": 4 * width,
            "targets": list(targets),
            "defender": defender,
            "choices": native["residual_choices"],
            "pairing_leaves": native["residual_pairing_leaves"],
        }
        replayed = replay_pairing_residual(4 * width, targets, certificate, defender)
        if replayed != result.get("replayed_states"):
            raise ValueError("compact replay count differs")
    elif isinstance(status, str) and status.startswith("unknown_"):
        if result.get("proof_checked") is not False or result.get("full_g7_defense") is not False:
            raise ValueError("compact unknown result claimed a proof")
        if status != "unknown_native_time_limit" and (
            native is None
            or native.get("status") != "unknown"
            or native.get("reason") != status.removeprefix("unknown_")
            or native.get("algorithm") != "dfpn-pairing64-portfolio-v2"
            or native.get("order_seed") != seed
            or (
                pairing_nodes == 0
                and any(
                    native.get(key) != 0
                    for key in ("pairing_attempts", "pairing_nodes", "pairing_leaves")
                )
            )
            or result.get("native_exit_code") != 0
            or result.get("native_statistics") != native
        ):
            raise ValueError("compact unknown native identity differs")
    else:
        raise ValueError("invalid compact strip status")
    return {
        "name": name,
        "width": width,
        "order_seed": seed,
        "pairing_nodes": pairing_nodes,
        "status": status,
        "proof_checked": result.get("proof_checked"),
        "full_g7_defense": result.get("full_g7_defense"),
        "visited": (native or {}).get("visited"),
        "replayed_states": replayed,
        "source_files_checked": len(sources),
        "config_sha256": digest(config_path),
        "result_sha256": digest(result_path),
        "native_output_sha256": digest(native_path),
        "native_reason": (native or {}).get("reason"),
        "lifecycle_sha256": digest(lifecycle_path),
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("run_root", type=Path)
    parser.add_argument("deployment", type=Path)
    parser.add_argument("result_archive", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    root = args.run_root.resolve(strict=True)
    deployment_path = args.deployment.resolve(strict=True)
    result_archive = args.result_archive.resolve(strict=True)
    if args.output.exists():
        parser.error("audit output must be new")
    deployment = json.loads(deployment_path.read_text())
    source_manifest_sha, source_manifest = verify_source_manifest(
        deployment_path.parent / "source"
    )
    widths = deployment.get("widths")
    seeds = deployment.get("order_seeds")
    pairing_nodes_values = deployment.get("pairing_nodes", [32])
    if (
        deployment.get("schema") != "connectplay-strip-diagonal-compact-deployment-v1"
        or not isinstance(widths, list)
        or len(widths) != 1
        or not isinstance(seeds, list)
        or len(seeds) != 1
        or pairing_nodes_values not in ([0], [32])
        or deployment.get("workers") != 1
        or deployment.get("nice") != 19
        or not 64 * 1024**3
        <= deployment.get("address_limit_bytes_per_child", 0)
        <= 256 * 1024**3
        or not 128 * 1024**3
        <= deployment.get("memory_floor_bytes", 0)
        <= 900 * 1024**3
        or deployment.get("max_states") != 1_000_000_000
        or datetime.fromisoformat(
            deployment.get("soft_stop_utc", "").replace("Z", "+00:00")
        ) >= datetime.fromisoformat(
            deployment.get("hard_deadline_utc", "").replace("Z", "+00:00")
        )
        or datetime.fromisoformat(
            deployment.get("hard_deadline_utc", "").replace("Z", "+00:00")
        ) > datetime(2026, 9, 6, 22, 8, tzinfo=UTC)
        or deployment.get("native_sha256") != NATIVE_SHA256
        or deployment.get("native_source_sha256") != SOURCE_SHA256
        or deployment.get("compact_acceptance_sha256") != ACCEPTANCE_SHA256
        or deployment.get("source_manifest_sha256") != source_manifest_sha
    ):
        raise ValueError("compact deployment identity differs")
    width, seed = widths[0], seeds[0]
    seconds = deployment["seconds_per_case"]
    expected_soft = datetime.fromisoformat(
        deployment["soft_stop_utc"].replace("Z", "+00:00")
    )
    expected_hard = datetime.fromisoformat(
        deployment["hard_deadline_utc"].replace("Z", "+00:00")
    )
    runner_path = deployment_path.parent / "source/tools/run_strip_diagonal_wide_manifest.py"
    if (
        not runner_path.is_file()
        or digest(runner_path) != deployment.get("runner_sha256")
        or not runner_binds_deadline(runner_path, "SOFT_STOP_EPOCH", expected_soft)
        or not runner_binds_deadline(runner_path, "HARD_DEADLINE_EPOCH", expected_hard)
    ):
        raise ValueError("compact runner does not bind the deployed operational deadlines")
    summary_path = root / "batch-summary.json"
    summary = json.loads(summary_path.read_text())
    summary_soft = datetime.fromisoformat(
        summary.get("soft_stop_utc", "").replace("Z", "+00:00")
    )
    summary_hard = datetime.fromisoformat(
        summary.get("hard_deadline_utc", "").replace("Z", "+00:00")
    )
    deadline_labels_match = (
        summary_soft == expected_soft and summary_hard == expected_hard
    )
    stale_display_only_labels = (
        summary_soft < expected_soft
        and summary_hard < expected_hard
        and summary_hard - summary_soft == expected_hard - expected_soft
    )
    if not (deadline_labels_match or stale_display_only_labels):
        raise ValueError("compact summary deadline labels have an unrecognized difference")
    summary_pairing_nodes_match = summary.get("pairing_nodes") == pairing_nodes_values
    stale_display_only_pairing_nodes = (
        pairing_nodes_values == [0] and summary.get("pairing_nodes") == [32]
    )
    lane_cpus = summary.get("lane_cpus")
    lane_busy = summary.get("lane_cpu_busy_fraction")
    if (
        summary.get("schema") != "connectplay-strip-diagonal-wide-budget-batch-v1"
        or summary.get("cases") != 1
        or summary.get("completed_cases") != 1
        or summary.get("max_states") != 1_000_000_000
        or summary.get("seconds_per_case") != seconds
        or summary.get("widths") != widths
        or not (summary_pairing_nodes_match or stale_display_only_pairing_nodes)
        or summary.get("order_seeds") != seeds
        or summary.get("all_exit_zero") is not True
        or summary.get("all_children_reaped") is not True
        or summary.get("no_hard_timeouts") is not True
        or summary.get("no_resource_stops") is not True
        or summary.get("no_soft_deadline_stops") is not True
        or summary.get("no_hard_deadline_stops") is not True
        or summary.get("source_unchanged") is not True
        or summary.get("supervisor_error") is not None
        or summary.get("source_manifest_sha256")
        != deployment.get("source_manifest_sha256")
        or summary.get("matrix_sha256") != deployment.get("matrix_sha256")
        or summary.get("native_sha256") != NATIVE_SHA256
        or summary.get("native_source_sha256") != SOURCE_SHA256
        or summary.get("memory_floor_bytes") != deployment["memory_floor_bytes"]
        or summary.get("disk_floor_bytes") != 100 * 1024**3
        or summary.get("address_limit_bytes_per_child")
        != deployment["address_limit_bytes_per_child"]
        or summary.get("maximum_selected_cpu_busy_fraction") != 0.2
        or summary.get("reserved_cpus") != deployment.get("reserved_cpus")
        or not isinstance(lane_cpus, list)
        or len(lane_cpus) != 1
        or lane_cpus[0] in deployment.get("reserved_cpus")
        or not isinstance(lane_busy, dict)
        or set(lane_busy) != {str(lane_cpus[0])}
        or any(type(value) not in (int, float) or value > 0.2 for value in lane_busy.values())
    ):
        raise ValueError("compact batch summary is incomplete or differs")
    control = audit_case(
        root,
        9,
        8,
        60,
        source_manifest,
        name="control-strip-09-diagonal-a-nodes032-seed008",
        max_states=5_000_000,
    )
    if control["status"] != "unsafe" or control["replayed_states"] != 2735:
        raise ValueError("compact cold control differs")
    case = audit_case(
        root,
        width,
        seed,
        seconds,
        source_manifest,
        pairing_nodes=pairing_nodes_values[0],
    )
    acceptance_path = deployment_path.parent / "source/compact-acceptance.json"
    _, acceptance_sha = read_record(acceptance_path, ACCEPTANCE_SHA256)
    report = {
        "schema": "connectplay-strip-diagonal-compact-cold-audit-v2",
        "verified": True,
        "method": "fresh geometry reconstruction plus independent Python pairing-residual replay",
        "deployment": str(deployment_path),
        "deployment_sha256": digest(deployment_path),
        "result_archive": str(result_archive),
        "result_archive_sha256": digest(result_archive),
        "result_archive_bytes": result_archive.stat().st_size,
        "compact_acceptance_sha256": acceptance_sha,
        "source_manifest_sha256": source_manifest_sha,
        "source_manifest_files_checked": len(source_manifest),
        "batch_summary_sha256": digest(summary_path),
        "deadline_binding": {
            "operational_runner_checked": True,
            "operational_soft_stop_utc": deployment["soft_stop_utc"],
            "operational_hard_deadline_utc": deployment["hard_deadline_utc"],
            "summary_soft_stop_utc": summary["soft_stop_utc"],
            "summary_hard_deadline_utc": summary["hard_deadline_utc"],
            "summary_labels_match_deployment": deadline_labels_match,
            "stale_display_only_summary_labels": stale_display_only_labels,
            "stale_display_offset_seconds": (
                (expected_hard - summary_hard).total_seconds()
                if stale_display_only_labels
                else 0
            ),
            "runner_sha256": digest(runner_path),
            "note": (
                "The frozen runner's operational epoch guards match deployment. "
                "A final-horizon handoff may retain earlier display-only summary literals. "
                "The exact offset is recorded; acceptance is based on the frozen operational "
                "runner's independently checked epoch guards."
            ),
        },
        "summary_pairing_nodes_binding": {
            "operational_deployment_value": pairing_nodes_values,
            "summary_display_value": summary.get("pairing_nodes"),
            "summary_matches_deployment": summary_pairing_nodes_match,
            "stale_display_only_value": stale_display_only_pairing_nodes,
            "individual_case_result_rebuilt_and_checked": True,
        },
        "control": control,
        "case": case,
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": (
            "A terminal result applies only to this fixed alternating diagonal A/B local model; "
            "every unknown status remains inconclusive."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = write_record(args.output, report)
    print(json.dumps({"verified": True, "case": case, "audit_sha256": sha}))


if __name__ == "__main__":
    main()
