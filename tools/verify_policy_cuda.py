"""Bounded real-CUDA acceptance, run only by the external research supervisor."""

import hashlib
import json
import os
import random
import sys
from pathlib import Path
from time import monotonic

import torch

from connectplay.policy_recombine import PythonCoordinates, TorchCoordinates
from tools.search_policy_recombine import main as search_main
from tools.search_policy_recombine import verify_run


def write_new(path, data):
    with path.open("x") as stream:
        stream.write(json.dumps(data, indent=2) + "\n")


def main():
    root = Path.cwd()
    expected_uuid = json.loads((root / "launch-config.json").read_text())["gpu_uuid"]
    assert os.environ["CUDA_VISIBLE_DEVICES"] == expected_uuid
    torch.set_num_threads(1)
    torch.set_num_interop_threads(1)
    assert torch.cuda.device_count() == 1
    torch.cuda.set_per_process_memory_fraction(0.05, 0)
    started = monotonic()
    cases = []
    for index, lines in enumerate((1, 7, 8, 9, 31, 32, 33, 63, 64, 65, 127, 192, 768, 1536)):
        for sparse in (False, True):
            rng = random.Random(70000 + 2 * index + sparse)
            kinds, policies, count = 2 + index % 7, 1 + index % 13, 16 + index
            masks = [[sum(1 << line for line in range(lines) if rng.random() < 0.13)
                      if sparse else rng.getrandbits(lines) for _ in range(policies)]
                     for _ in range(kinds)]
            starts = [[rng.randrange(policies) for _ in range(kinds)] for _ in range(count)]
            orders = []
            for _ in range(5):
                kind_order, policy_order = list(range(kinds)), list(range(policies))
                rng.shuffle(kind_order)
                rng.shuffle(policy_order)
                orders.append((kind_order, policy_order))
            expected = PythonCoordinates(masks, lines).run(starts, orders)
            actual = TorchCoordinates(masks, lines, device="cuda:0").run(starts, orders)
            assert actual == expected, (index, sparse)
            cases.append({"index": index, "lines": lines, "sparse": sparse,
                          "exact_equal": True, "result_sha256": hashlib.sha256(
                              json.dumps(actual, separators=(",", ":")).encode()).hexdigest()})
    write_new(root / "cuda-differential.json", {
        "verified": True, "cases": cases, "torch": torch.__version__,
        "device": torch.cuda.get_device_name(0), "gpu_uuid": expected_uuid,
        "seconds": monotonic() - started,
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(0)})
    output = root / "cuda-control"
    sys.argv = ["search_policy_recombine.py", "--geometries", str(root / "inputs/geometries.json"),
                "--library", str(root / "inputs/old-library.json.gz"),
                "--output", str(output), "--geometry-limit", "1", "--restarts", "256",
                "--batch-size", "64", "--sweeps", "4", "--seconds", "15",
                "--wall-seconds", "60", "--backend", "torch", "--device", "cuda:0"]
    search_main()
    verification = verify_run(output)
    case = json.loads((output / "case-0000.json").read_text())
    assert case["coverage"]["covered"] == 176 and case["coverage"]["total"] == 192
    assert case["search"]["restarts_completed"] == 256
    write_new(root / "cuda-acceptance.json", {
        "verified": True, "differential_cases": len(cases), "independent_verify": verification,
        "coverage": [176, 192], "restarts_completed": 256, "gpu_uuid": expected_uuid,
        "seconds": monotonic() - started, "optimality_claim": False,
        "peak_allocated_bytes": torch.cuda.max_memory_allocated(0)})
    print(json.dumps({"verified": True, "device": "cuda:0", "cases": len(cases)}), flush=True)


if __name__ == "__main__":
    main()
