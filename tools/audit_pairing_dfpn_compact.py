"""Audit a compact DFPN memo backend against the accepted v2 executable."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
from pathlib import Path
from random import Random

from connectplay.block_search import LocalGame
from connectplay.immutable_records import write_record
from connectplay.pairing_residual import FORMAT, replay_pairing_residual


ROOT = Path(__file__).resolve().parents[1]
ACCEPTED = ROOT / (
    "certificates/defense-pairing-dfpn-portfolio-v2/"
    "pairing-dfpn-portfolio-static"
)
COMPACT = ROOT / (
    "certificates/defense-pairing-dfpn-compact-v1/build-v2b-bytes/"
    "pairing-dfpn-compact-bytes-static"
)
COMPACT_UBSAN = ROOT / (
    "certificates/defense-pairing-dfpn-compact-v1/build-v2b-bytes/"
    "pairing-dfpn-compact-bytes-ubsan"
)
SOURCE = ROOT / "tools/local_game_pairing_dfpn_compact_bytes.cpp"
MEMORY_CONTROL = ROOT / (
    "certificates/defense-pairing-dfpn-compact-v1/"
    "width9-memory-control-v4-bytes/report.json"
)


def digest(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def corpus() -> list[tuple[int, list[int]]]:
    rng = Random(202609062130)
    cases = []
    for size in (4, 6, 8):
        for _ in range(96):
            active_count = rng.randrange(2, size + 1)
            active = rng.sample(range(size), active_count)
            pool = [
                mask
                for mask in range(1, 1 << size)
                if (mask & ~sum(1 << vertex for vertex in active)) == 0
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
        raise ValueError(f"{binary.name} wrote stderr")
    return completed.stdout.encode()


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    paths = (ACCEPTED, COMPACT, COMPACT_UBSAN, SOURCE, MEMORY_CONTROL)
    if not all(path.is_file() for path in paths):
        raise ValueError("an audit input is absent")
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
            expected = run(ACCEPTED, request, seed, nodes)
            outputs = {
                "compact_static": run(COMPACT, request, seed, nodes),
                "compact_ubsan": run(COMPACT_UBSAN, request, seed, nodes),
            }
            if any(value != expected for value in outputs.values()):
                raise ValueError("compact output differs from accepted v2 output")
            answers = [json.loads(line) for line in expected.splitlines()]
            if len(answers) != len(cases):
                raise ValueError("native batch output count differs")
            terminal = 0
            for (size, targets), safe, answer in zip(cases, truth, answers, strict=True):
                if answer["status"] == "unknown":
                    continue
                if answer["status"] != ("safe" if safe else "unsafe"):
                    raise ValueError("native result differs from independent LocalGame")
                certificate = {
                    "format": FORMAT,
                    "size": size,
                    "targets": targets,
                    "defender": safe,
                    "choices": answer["residual_choices"],
                    "pairing_leaves": answer["residual_pairing_leaves"],
                }
                replay_pairing_residual(size, targets, certificate, safe)
                terminal += 1
                replayed += 1
            rows.append(
                {
                    "pairing_nodes": nodes,
                    "order_seed": seed,
                    "cases": len(cases),
                    "terminal_replayed": terminal,
                    "stdout_sha256": hashlib.sha256(expected).hexdigest(),
                    "byte_identical_static_and_ubsan": True,
                }
            )
    memory = json.loads(MEMORY_CONTROL.read_text())
    if (
        memory.get("byte_identical") is not True
        or not 0 < memory.get("rss_ratio_compact_over_accepted", 2) < 1
    ):
        raise ValueError("width-9 memory control is not accepted")
    report = {
        "schema": "connectplay-pairing-dfpn-compact-acceptance-v1",
        "accepted": True,
        "method": "byte-for-byte differential batches plus independent minimax and proof replay",
        "cases_per_configuration": len(cases),
        "configurations": len(rows),
        "native_cases_per_binary": len(cases) * len(rows),
        "terminal_proofs_replayed": replayed,
        "rows": rows,
        "memory_control": str(MEMORY_CONTROL.relative_to(ROOT)),
        "memory_control_sha256": digest(MEMORY_CONTROL),
        "width9_rss_ratio_compact_over_accepted": memory[
            "rss_ratio_compact_over_accepted"
        ],
        "sources": {
            str(path.relative_to(ROOT)): digest(path)
            for path in (SOURCE, ACCEPTED, COMPACT, COMPACT_UBSAN)
        },
        "current_tool_sha256": digest(Path(__file__)),
        "boundary": "The compact backend preserves the accepted finite solver on this differential corpus; any released large result still requires the existing independent residual-certificate replay.",
    }
    args.output.parent.mkdir(parents=True, exist_ok=True)
    sha = write_record(args.output, report)
    print(json.dumps({"accepted": True, "audit_sha256": sha, "replayed": replayed}))


if __name__ == "__main__":
    main()
