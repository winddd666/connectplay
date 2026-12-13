"""One bounded final probe per source/kind on each immutable terminal dual."""

import argparse
import gzip
import hashlib
import json
import subprocess
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from time import monotonic

from connectplay.swap_transport import (
    make_question,
    native_input,
    source_identity,
    verify_proposal,
    verify_question,
)

ROOT = Path(__file__).resolve().parents[1]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    bindings = {}

    def read(path, expected=None):
        raw = path.read_bytes()
        digest = hashlib.sha256(raw).hexdigest()
        if expected is not None and digest != expected:
            raise ValueError("frozen input or source bytes changed: " + str(path))
        bindings[str(path.resolve())] = digest
        return raw

    def write(path, value):
        raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2) + "\n").encode()
        with path.open("xb") as stream:
            stream.write(raw)

    prepared = ROOT / "certificates/defense-arbitrary-label-v1/prepared-g1-v1"
    matrix = json.loads(
        read(
            prepared / "matrix.json",
            "9aa75538643273e348fc5dfc45acfa4af2f4a65abbe163d88426af0c77f1cfd7",
        )
    )
    identities = []
    for source in matrix["sources"]:
        raws = [
            read(prepared / source[role]["path"], source[role]["sha256"])
            for role in ("release", "pool", "verification")
        ]
        identities.append(source_identity(*raws, source["expected"]))
    native = ROOT / "certificates/defense-arbitrary-label-v1/control-v2/price-label-swaps"
    read(native, "bc3032e5de5361dccb5f4d13333e49d06ad7b95cd7c06ecf1e7dc79a511b9ef4")
    final = ROOT / "certificates/defense-arbitrary-label-loop-independent-v1/final11020-v1"
    bounds = []
    hashes = [
        "5f297b441bc57a16a5b2adb54f3cf176786a5624fd69098e976f5d68e0381e45",
        "ef5f6261ffece5b7dd32be75828bf2c7393095b0f0d666916957da4382718bbd",
    ]
    problems = []
    for geometry in (0, 1):
        folder = final / f"geometry-{geometry:03d}"
        bounds.append(read(folder / "periodic-bound.json", hashes[geometry]))
        problems.append(json.loads(gzip.decompress(read(folder / "problem.json.gz"))))
    if problems[0]["policy_targets"] != problems[1]["policy_targets"]:
        raise ValueError("locked geometries do not share the same cumulative families")
    existing = {tuple(family) for family in problems[0]["policy_targets"]}
    mappings = {}
    for case in matrix["cases"]:
        raw = read(prepared / case["native_input"]["path"], case["native_input"]["sha256"])
        seeds = [list(map(int, line.split())) for line in raw.decode().splitlines()[-1152:]]
        seeds += [
            row["verification"]["permutation"]
            for row in problems[0]["verified_arbitrary_transport_additions"]
            if row["source_index"] == case["source_index"]
        ]
        mappings[case["name"]] = seeds
    for name in (
        "tools/run_final_label_probes.py",
        "src/connectplay/swap_transport.py",
        "tools/price_label_swaps.cpp",
        "src/connectplay/label_transport.py",
    ):
        destination = args.output / "source" / name
        destination.parent.mkdir(parents=True, exist_ok=True)
        write(destination, read(ROOT / name))
    write(args.output / "input-manifest.json", bindings)
    write(args.output / "source-identities.json", identities)
    tasks = []
    for geometry in (0, 1):
        folder = args.output / f"geometry-{geometry:03d}"
        folder.mkdir()
        write(folder / "bound.json", bounds[geometry])
        for case in matrix["cases"]:
            tasks.append((geometry, case))

    def run(item):
        geometry, case = item
        folder = args.output / f"geometry-{geometry:03d}" / case["name"]
        folder.mkdir()
        identity = identities[case["source_index"]]
        question = make_question(
            bounds[geometry], case["kind"], identity["source_targets"], case["source_index"]
        )
        verify_question(question, bounds[geometry], identity["source_targets"])
        write(folder / "question.json", question)
        write(
            folder / "native.txt",
            native_input(
                24, question["source_targets"], question["lines"], mappings[case["name"]]
            ),
        )
        started = monotonic()
        try:
            result = subprocess.run(
                [
                    str(native),
                    "--search",
                    str(folder / "native.txt"),
                    "0.5",
                    "1000000",
                    str(case["random_seed"] + 17000 + geometry * 1000),
                    str(question["threshold"]),
                ],
                capture_output=True,
                timeout=5,
                check=False,
            )
        except subprocess.TimeoutExpired as error:
            write(folder / "native.jsonl", error.stdout or b"")
            write(folder / "native.stderr", error.stderr or b"")
            row = {"geometry": geometry, "case": case["name"], "status": "unknown_timeout"}
            write(folder / "lifecycle.json", row)
            return row
        write(folder / "native.jsonl", result.stdout)
        write(folder / "native.stderr", result.stderr)
        if result.returncode:
            row = {
                "geometry": geometry,
                "case": case["name"],
                "status": "unknown_native_failure",
                "exit_code": result.returncode,
            }
            write(folder / "lifecycle.json", row)
            return row
        proposals = [json.loads(line) for line in result.stdout.splitlines()]
        if not proposals or proposals[-1]["event"] not in (
            "threshold_proposal",
            "budget_exhausted",
        ):
            raise ValueError("native did not finish its bounded proposal")
        reports = [verify_proposal(question, proposal, identity) for proposal in proposals]
        report = reports[-1]
        write(folder / "verification.json", report)
        write(folder / "all-emitted-verifications.json", reports)
        new = report["threshold_reached"] and tuple(report["targets"]) not in existing
        if report["threshold_reached"] and not new:
            raise ValueError("locked exact bound failed to contain a known family")
        row = {
            "geometry": geometry,
            "case": case["name"],
            "status": "new_verified_transport" if new else "bounded_search_no_threshold",
            "score": report["physical_score"]["score"],
            "threshold": question["threshold"],
            "raw": report["physical_score"]["raw"],
            "maximum_raw_seen": max(r["physical_score"]["raw"] for r in reports),
            "seconds": monotonic() - started,
            "native_seconds": proposals[-1]["seconds"],
            "verification_sha256": hashlib.sha256(
                (folder / "verification.json").read_bytes()
            ).hexdigest(),
            "all_bijections_closed": False,
        }
        write(folder / "lifecycle.json", row)
        return row

    started = monotonic()
    with ThreadPoolExecutor(max_workers=2) as executor:
        rows = list(executor.map(run, tasks))
    for path, expected in bindings.items():
        if hashlib.sha256(Path(path).read_bytes()).hexdigest() != expected:
            raise ValueError("source changed during final bounded probes")
    summary = {
        "cases": rows,
        "seconds": monotonic() - started,
        "new_threshold_transports": sum(row["status"] == "new_verified_transport" for row in rows),
        "locked_inputs_modified": False,
        "new_lp_solve_performed": False,
        "all_bijections_closed": False,
        "maximum_concurrent_native_workers": 2,
    }
    write(args.output / "summary.json", summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
