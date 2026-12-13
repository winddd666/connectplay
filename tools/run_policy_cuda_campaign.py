"""One bounded CUDA process for the frozen 192-case certified-policy campaign."""

import hashlib
import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path
from time import monotonic

import torch

GPU_UUID = "GPU-0436467a-72c8-252a-1471-841deb75d0c8"


def write_new(path, value):
    with path.open("x") as stream:
        json.dump(value, stream, indent=2)
        stream.write("\n")


def digest(path):
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def main():
    root = Path.cwd().resolve()
    launch = json.loads((root / "launch-config.json").read_text())
    if str(root) != launch["root"] or not root.is_relative_to("/home/amax/xzq"):
        raise ValueError("driver must run in its configured xzq directory")
    if os.environ.get("CUDA_VISIBLE_DEVICES") != GPU_UUID or launch["gpu_uuid"] != GPU_UUID:
        raise ValueError("driver is not restricted to the authorized GPU UUID")
    source_manifest = json.loads((root / "source-manifest.json").read_text())
    for name, entry in source_manifest["files"].items():
        if digest(root / name) != entry["sha256"]:
            raise ValueError(f"frozen source or input hash mismatch: {name}")
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    if torch.cuda.device_count() != 1:
        raise ValueError("expected exactly one visible GPU")
    # All search and verification execute below in this same Python process.
    # The external supervisor also preserves 16 GiB of free device memory.
    torch.cuda.set_per_process_memory_fraction(0.15, 0)
    from tools.search_policy_recombine import main as search_main
    from tools.search_policy_recombine import verify_run

    started = monotonic()
    lifecycle_path = root / "driver-lifecycle.jsonl"

    def event(name, **fields):
        with lifecycle_path.open("a") as stream:
            stream.write(json.dumps({"event": name, "utc": datetime.now(UTC).isoformat(),
                                     "elapsed_seconds": monotonic() - started, **fields}) + "\n")

    event("driver_started", pid=os.getpid(), gpu_uuid=GPU_UUID,
          allocation_fraction=0.15, torch=torch.__version__,
          device=torch.cuda.get_device_name(0), optimality_claim=False)
    output = root / "results"
    sys.argv = ["search_policy_recombine.py", "--geometries", str(root / "inputs/geometries.json"),
                "--library", str(root / "inputs/old-library.json.gz"),
                "--library", str(root / "inputs/static-library.json.gz"),
                "--library", str(root / "inputs/cooperative-library.json.gz"),
                "--output", str(output), "--periods", "1x1", "2x1", "1x2", "2x2",
                "--restarts", "65536", "--batch-size", "1024", "--sweeps", "4",
                "--seconds", "12", "--wall-seconds", "4400", "--cpu-threads", "1",
                "--backend", "torch", "--device", "cuda:0"]
    write_new(root / "driver-config.json", {
        "argv": sys.argv, "allocation_fraction": 0.15, "gpu_uuid": GPU_UUID,
        "expected_cases": 192, "external_hard_seconds": launch["max_seconds"],
        "search_wall_seconds": 4400, "verification_reserve_seconds": 990,
        "optimality_claim": False})
    try:
        search_main()
        event("search_completed", peak_allocated_bytes=torch.cuda.max_memory_allocated(0))
        verification = verify_run(output)
        write_new(root / "independent-verification.json", verification)
        summary = json.loads((output / "summary.json").read_text())
        improvements = [row for row in summary["cases"] if row["covered"] * 12 > row["total"] * 11]
        result = {"verified": True, "expected_cases": 192,
                  "completed_cases": len(verification["cases"]),
                  "complete_declared_matrix": len(verification["cases"]) == 192,
                  "strictly_above_eleven_twelfths": improvements,
                  "seconds": monotonic() - started, "gpu_uuid": GPU_UUID,
                  "peak_allocated_bytes": torch.cuda.max_memory_allocated(0),
                  "optimality_claim": False}
        write_new(root / "campaign-result.json", result)
        event("verification_completed", completed_cases=len(verification["cases"]),
              improvements=len(improvements), optimality_claim=False)
        print(json.dumps(result), flush=True)
    except BaseException as error:
        event("driver_failed", error_type=type(error).__name__, error=str(error),
              mathematical_conclusion=False)
        write_new(root / "driver-failure.json", {"type": type(error).__name__,
                                                "error": str(error),
                                                "mathematical_conclusion": False})
        raise
    finally:
        event("driver_finished", peak_allocated_bytes=torch.cuda.max_memory_allocated(0))
        artifacts = {}
        for directory in (root / "inputs", output):
            if directory.exists():
                for path in sorted(directory.rglob("*")):
                    if path.is_file():
                        artifacts[str(path.relative_to(root))] = {
                            "sha256": digest(path), "bytes": path.stat().st_size}
        for name in ("driver-config.json", "driver-lifecycle.jsonl", "driver-failure.json",
                     "independent-verification.json", "campaign-result.json"):
            path = root / name
            if path.exists():
                artifacts[name] = {"sha256": digest(path), "bytes": path.stat().st_size}
        write_new(root / "artifact-manifest.json", {
            "files": artifacts, "source_manifest_sha256": digest(root / "source-manifest.json"),
            "note": "Live supervisor and guard logs require a final post-exit inventory."})


if __name__ == "__main__":
    main()
