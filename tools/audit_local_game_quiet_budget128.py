"""Differential and boundary controls for local_game_quiet_budget128.cpp."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
import subprocess
from functools import cache
from pathlib import Path

from connectplay.immutable_records import write_record


def brute(size: int, targets: tuple[int, ...], budget: int) -> bool:
    full = (1 << size) - 1

    @cache
    def attack(black: int, white: int, quiet: int) -> bool:
        live = [target & ~black for target in targets if not target & white]
        if any(rest.bit_count() <= 1 for rest in live):
            return True
        if not live:
            return False
        free = full & ~(black | white)
        moves = free if quiet else 0
        if not quiet:
            for rest in live:
                if rest.bit_count() == 2:
                    moves |= rest
        while moves:
            move = moves & -moves
            moves ^= move
            threats = {
                rest ^ move
                for rest in live
                if rest.bit_count() == 2 and rest & move
            }
            if len(threats) >= 2:
                return True
            if threats:
                reply = next(iter(threats))
                if attack(black | move, white | reply, quiet):
                    return True
            else:
                replies = free ^ move
                all_winning = True
                while replies:
                    reply = replies & -replies
                    replies ^= reply
                    if not attack(black | move, white | reply, quiet - 1):
                        all_winning = False
                        break
                if all_winning:
                    return True
        return False

    return attack(0, 0, budget)


def native(binary: Path, size: int, targets: tuple[int, ...], budget: int) -> dict:
    request = " ".join(
        map(str, (size, 1_000_000, 5, budget, 0, len(targets), *targets))
    )
    completed = subprocess.run(
        ["prlimit", "--as=1073741824", "--", str(binary)],
        input=request + "\n",
        text=True,
        capture_output=True,
        timeout=10,
        check=False,
    )
    if completed.returncode or completed.stderr:
        raise ValueError(f"native control failed: {completed.returncode} {completed.stderr}")
    answer = json.loads(completed.stdout)
    if (
        answer.get("schema") != "connectplay-quiet-budget-refutation128-v1"
        or answer.get("board_size") != size
        or answer.get("raw_targets") != list(targets)
        or answer.get("quiet_budget") != budget
    ):
        raise ValueError("native root binding differs")
    return answer


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("binary", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--binary-sha256", required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    binary = args.binary.resolve(strict=True)
    binary_sha = hashlib.sha256(binary.read_bytes()).hexdigest()
    if binary_sha != args.binary_sha256:
        raise ValueError("binary hash differs")

    cases = [
        (2, (3,), 0),
        (2, (1,), 1),
        (4, (3, 5), 0),
        (4, (15,), 1),
        (6, (3, 12, 48), 2),
        (128, ((1 << 126) | (1 << 127),), 0),
        (128, (1 << 127,), 0),
    ]
    generator = random.Random(20260906)
    for size in (2, 4, 6, 8):
        masks = list(range(1, 1 << size))
        for number in range(12):
            count = generator.randint(1, min(8, len(masks)))
            targets = tuple(generator.sample(masks, count))
            budget = number % (min(2, size // 2) + 1)
            cases.append((size, targets, budget))

    status_counts = {"refuted": 0, "provisional_attack": 0}
    comparisons = []
    for size, targets, budget in cases:
        expected = "provisional_attack" if brute(size, targets, budget) else "refuted"
        answer = native(binary, size, targets, budget)
        if answer.get("status") != expected:
            raise ValueError(
                f"small-board differential mismatch: {(size, targets, budget)}"
            )
        status_counts[expected] += 1
        comparisons.append(
            {
                "size": size,
                "target_count": len(targets),
                "quiet_budget": budget,
                "status": expected,
            }
        )

    invalid = {}
    for name, request in {
        "odd_board": "3 10 1 0 0 1 3\n",
        "board_over_128": "130 10 1 0 0 1 3\n",
        "budget_too_large": "4 10 1 3 0 1 3\n",
        "target_out_of_range": "4 10 1 0 0 1 16\n",
        "zero_target": "4 10 1 0 0 1 0\n",
    }.items():
        completed = subprocess.run(
            ["prlimit", "--as=1073741824", "--", str(binary)],
            input=request,
            text=True,
            capture_output=True,
            timeout=10,
            check=False,
        )
        invalid[name] = completed.returncode == 2 and not completed.stdout
    if not all(invalid.values()):
        raise ValueError(f"invalid input accepted: {invalid}")

    target = tuple((1 << cell) | (1 << (cell + 1)) for cell in range(0, 16, 2))
    limited_request = " ".join(map(str, (16, 1, 5, 1, 0, len(target), *target)))
    completed = subprocess.run(
        ["prlimit", "--as=1073741824", "--", str(binary)],
        input=limited_request + "\n",
        text=True,
        capture_output=True,
        timeout=10,
        check=True,
    )
    limited = json.loads(completed.stdout)
    if limited.get("status") != "unknown" or limited.get("reason") != "state_limit":
        raise ValueError("state limit did not fail closed")

    time_request = " ".join(
        map(str, (16, 1_000_000, 0.000000000001, 1, 0, len(target), *target))
    )
    completed = subprocess.run(
        ["prlimit", "--as=1073741824", "--", str(binary)],
        input=time_request + "\n",
        text=True,
        capture_output=True,
        timeout=10,
        check=True,
    )
    timed = json.loads(completed.stdout)
    if timed.get("status") != "unknown" or timed.get("reason") != "time_limit":
        raise ValueError("time limit did not fail closed")

    report = {
        "schema": "connectplay-quiet-budget128-native-acceptance-v1",
        "verified": True,
        "binary_sha256": binary_sha,
        "source_sha256": hashlib.sha256(
            Path("tools/local_game_quiet_budget128.cpp").read_bytes()
        ).hexdigest(),
        "auditor_sha256": hashlib.sha256(Path(__file__).read_bytes()).hexdigest(),
        "small_board_differential_cases": len(comparisons),
        "status_counts": status_counts,
        "comparisons": comparisons,
        "invalid_input_rejections": invalid,
        "state_limit_fails_closed": True,
        "time_limit_fails_closed": True,
    }
    sha = write_record(args.output, report)
    print(json.dumps({"verified": True, "sha256": sha}))


if __name__ == "__main__":
    main()
