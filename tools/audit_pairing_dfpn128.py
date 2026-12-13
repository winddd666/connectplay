"""Accept the two-word DFPN backend before any width-11 prototype run."""

from __future__ import annotations

import argparse
import copy
import hashlib
import json
import os
import subprocess
from pathlib import Path
from random import Random

from connectplay.block_search import LocalGame
from connectplay.immutable_records import write_record
from connectplay.pairing_residual128 import (
    FORMAT128,
    raw_targets_sha256,
    replay_pairing_residual128,
)

ROOT = Path(__file__).resolve().parents[1]
ACCEPTED64 = ROOT / (
    "certificates/defense-pairing-dfpn-compact-v1/build-v2b-bytes/"
    "pairing-dfpn-compact-bytes-static"
)
STATIC128 = ROOT / (
    "certificates/defense-strip-edge-coupled-v1/build-pairing128-v1/"
    "pairing-dfpn128-static"
)
UBSAN128 = ROOT / (
    "certificates/defense-strip-edge-coupled-v1/build-pairing128-v1/"
    "pairing-dfpn128-ubsan"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def corpus() -> list[tuple[int, list[int]]]:
    rng = Random(202609062130)
    cases = []
    for size in (4, 6, 8):
        for _ in range(96):
            active = rng.sample(range(size), rng.randrange(2, size + 1))
            active_mask = sum(1 << vertex for vertex in active)
            pool = [
                mask
                for mask in range(1, 1 << size)
                if mask & ~active_mask == 0
            ]
            targets = rng.sample(pool, rng.randrange(0, min(20, len(pool)) + 1))
            if targets and rng.randrange(3) == 0:
                targets.extend((targets[0], (1 << size) - 1))
            cases.append((size, targets))
    return cases


def run(binary: Path, request: str, seed: int, nodes: int) -> bytes:
    completed = subprocess.run(
        [str(binary)],
        input=request,
        text=True,
        capture_output=True,
        check=True,
        timeout=180,
        env={
            **os.environ,
            "CONNECTPLAY_ORDER_SEED": str(seed),
            "CONNECTPLAY_PAIRING_NODES": str(nodes),
        },
    )
    if completed.stderr:
        raise ValueError(f"{binary.name} wrote stderr: {completed.stderr[-500:]}")
    return completed.stdout.encode()


def semantic(raw: bytes) -> list[dict]:
    rows = [json.loads(line) for line in raw.splitlines()]
    for row in rows:
        row.pop("certificate_format", None)
        row.pop("algorithm", None)
    return rows


def certificate(size: int, targets: list[int], answer: dict) -> dict:
    safe = answer["status"] == "safe"
    return {
        "format": FORMAT128,
        "size": size,
        "targets": targets,
        "raw_targets_sha256": raw_targets_sha256(targets),
        "defender": safe,
        "choices": answer["residual_choices"],
        "pairing_leaves": answer["residual_pairing_leaves"],
    }


def expect_rejection(function) -> bool:
    try:
        function()
    except ValueError:
        return True
    return False


def tamper_controls() -> dict[str, bool]:
    attack_targets = [1 << 127]
    attack_request = " ".join(
        map(str, (128, 100_000, 2, len(attack_targets), *attack_targets))
    ) + "\n"
    attack_answer = json.loads(run(STATIC128, attack_request, 8, 32))
    if attack_answer["status"] != "unsafe":
        raise ValueError("high-bit attack control differs")
    attack = certificate(128, attack_targets, attack_answer)
    replay_pairing_residual128(128, attack_targets, attack, False)

    pairing_targets = [3, 12, 48]
    pairing_request = " ".join(
        map(str, (6, 100_000, 2, len(pairing_targets), *pairing_targets))
    ) + "\n"
    pairing_answer = json.loads(run(STATIC128, pairing_request, 8, 32))
    pairing = certificate(6, pairing_targets, pairing_answer)
    replay_pairing_residual128(6, pairing_targets, pairing, True)
    if not pairing["pairing_leaves"]:
        raise ValueError("pairing control did not exercise an explicit leaf")

    wrong_size = copy.deepcopy(attack)
    wrong_size["size"] = 126
    wrong_side = copy.deepcopy(attack)
    wrong_side["defender"] = True
    missing_choice = copy.deepcopy(attack)
    missing_choice["choices"] = []
    wrong_turn = copy.deepcopy(attack)
    wrong_turn["choices"][0][0] = 127
    unreachable = copy.deepcopy(attack)
    unreachable["choices"].append([126, [1], 0])
    invalid_target = copy.deepcopy(attack)
    invalid_target["targets"] = [1 << 128]
    one_bit_target_mutation = copy.deepcopy(attack)
    one_bit_target_mutation["targets"] = [1 << 126]
    overlap = copy.deepcopy(pairing)
    pairs = overlap["pairing_leaves"][0][2]
    pairs[1][0] = pairs[0][0]

    overflow = subprocess.run(
        [str(STATIC128)],
        input=f"128 100 0 1 {1 << 128}\n",
        text=True,
        capture_output=True,
        check=False,
    )
    return {
        "wrong_size": expect_rejection(
            lambda: replay_pairing_residual128(128, attack_targets, wrong_size, False)
        ),
        "wrong_side": expect_rejection(
            lambda: replay_pairing_residual128(128, attack_targets, wrong_side, False)
        ),
        "missing_choice": expect_rejection(
            lambda: replay_pairing_residual128(
                128, attack_targets, missing_choice, False
            )
        ),
        "wrong_turn": expect_rejection(
            lambda: replay_pairing_residual128(128, attack_targets, wrong_turn, False)
        ),
        "unreachable_choice": expect_rejection(
            lambda: replay_pairing_residual128(
                128, attack_targets, unreachable, False
            )
        ),
        "target_outside_board": expect_rejection(
            lambda: replay_pairing_residual128(
                128, attack_targets, invalid_target, False
            )
        ),
        "one_bit_target_mask_mutation": expect_rejection(
            lambda: replay_pairing_residual128(
                128, attack_targets, one_bit_target_mutation, False
            )
        ),
        "overlapping_pair": expect_rejection(
            lambda: replay_pairing_residual128(6, pairing_targets, overlap, True)
        ),
        "decimal_overflow": overflow.returncode == 2 and not overflow.stdout,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    sources = (
        ACCEPTED64,
        STATIC128,
        UBSAN128,
        ROOT / "tools/local_game_pairing_dfpn128.cpp",
        ROOT / "tools/residual_pairing128.hpp",
        ROOT / "src/connectplay/pairing_residual128.py",
    )
    if not all(path.is_file() for path in sources):
        raise ValueError("pairing128 acceptance input is absent")

    cases = corpus()
    request = "".join(
        " ".join(map(str, (size, 200_000, 2, len(targets), *targets))) + "\n"
        for size, targets in cases
    )
    truth = [LocalGame(size, targets).safe() for size, targets in cases]
    rows = []
    replayed = 0
    for nodes in (0, 32):
        for seed in (0, 1, 8, 2**64 - 1):
            old_raw = run(ACCEPTED64, request, seed, nodes)
            static_raw = run(STATIC128, request, seed, nodes)
            ubsan_raw = run(UBSAN128, request, seed, nodes)
            old, static, ubsan = map(semantic, (old_raw, static_raw, ubsan_raw))
            if old != static or static != ubsan:
                raise ValueError("pairing128 differs from the accepted <=64 backend")
            if len(static) != len(cases):
                raise ValueError("pairing128 batch output count differs")
            terminal = 0
            for (size, targets), safe, answer in zip(
                cases, truth, static, strict=True
            ):
                if answer["status"] == "unknown":
                    continue
                if answer["status"] != ("safe" if safe else "unsafe"):
                    raise ValueError("pairing128 differs from independent minimax")
                proof = certificate(size, targets, answer)
                replay_pairing_residual128(size, targets, proof, safe)
                terminal += 1
                replayed += 1
            rows.append(
                {
                    "pairing_nodes": nodes,
                    "order_seed": seed,
                    "cases": len(cases),
                    "terminal_replayed": terminal,
                    "semantic_output_sha256": hashlib.sha256(
                        json.dumps(static, separators=(",", ":"), sort_keys=True).encode()
                    ).hexdigest(),
                    "accepted64_static128_ubsan128_equal": True,
                }
            )

    tamper = tamper_controls()
    if not all(tamper.values()):
        raise ValueError(f"pairing128 tamper rejection failed: {tamper}")
    report = {
        "schema": "connectplay-pairing-dfpn128-acceptance-v2",
        "accepted": True,
        "cases_per_configuration": len(cases),
        "configurations": len(rows),
        "native_cases_per_binary": len(cases) * len(rows),
        "terminal_proofs_replayed": replayed,
        "rows": rows,
        "tamper_rejections": tamper,
        "high_bit_controls": 2,
        "sources": {str(path.relative_to(ROOT)): digest(path) for path in sources},
        "tool_sha256": digest(Path(__file__)),
        "boundary": (
            "Acceptance covers this <=64 differential corpus, high-bit parser cases, "
            "raw physical target-mask identity, and certificate replay. Every later "
            "terminal result still needs replay."
        ),
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = write_record(args.output, report)
    print(json.dumps({"accepted": True, "sha256": sha, "replayed": replayed}))


if __name__ == "__main__":
    main()
