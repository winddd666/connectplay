"""Bounded g1 extended-dual / verified label-transport column generation."""

import argparse
import gzip
import hashlib
import json
import subprocess
import sys
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from fractions import Fraction
from pathlib import Path
from time import monotonic

from verify_static_pairing_lp import verify_geometry

from connectplay.periodic_capacity import check_bound
from connectplay.static_pairing_lp import check_dual, rational, semantic_sha256
from connectplay.static_pairing_lp_highs import propose
from connectplay.swap_transport import (
    make_question,
    native_input,
    source_identity,
    verify_proposal,
    verify_question,
)

ROOT = Path(__file__).resolve().parents[1]
BASE = ROOT / "certificates/defense-static-pairing-lp-v1/round11017-v1/geometry-001"
INPUT = ROOT / "certificates/defense-arbitrary-label-v1/prepared-g1-v1"
NATIVE = ROOT / "certificates/defense-arbitrary-label-v1/control-v2/price-label-swaps"
NATIVE_SHA = "bc3032e5de5361dccb5f4d13333e49d06ad7b95cd7c06ecf1e7dc79a511b9ef4"


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def read(path):
    raw = path.read_bytes()
    return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)


def write(path, value):
    raw = value if isinstance(value, bytes) else (json.dumps(value, indent=2) + "\n").encode()
    if path.suffix == ".gz" and not isinstance(value, bytes):
        raw = gzip.compress(raw, mtime=0)
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("xb") as stream:
        stream.write(raw)


def wrapper(problem, result, problem_path, result_path):
    exact = check_dual(problem, result["certificate"])
    counts = []
    for kind in problem["kinds"]:
        cache = {s: dict(Counter(r for i, r in enumerate(kind["residues"]) if s >> i & 1))
                 for s in set(kind["policy_signatures"])}
        counts.append([cache[s] for s in kind["policy_signatures"]])
    finite = check_bound(counts, problem["line_count"], result["certificate"]["weights"])
    maxima = [rational(row["t"]) for row in result["certificate"]["local_duals"]]
    finite_maxima = [Fraction(*v) for v in finite["kind_maxima"]]
    for finite_max, maximum, local in zip(finite_maxima, maxima, exact["kinds"], strict=True):
        if finite_max > maximum or rational(local["matching_relaxation_bound"]) > maximum:
            raise ValueError("periodic actual maxima exceed the full static dual")
    upper = problem["line_count"] - sum(map(rational, finite["weights"])) + sum(maxima)
    if upper != rational(result["certificate"]["upper_bound"]):
        raise ValueError("extended and periodic upper bounds differ")
    certificate = dict(finite, kind_maxima=[[v.numerator, v.denominator] for v in maxima],
        declared_policy_maxima=finite["kind_maxima"],
        upper_bound=[upper.numerator, upper.denominator],
        density_upper_bound=[(upper / problem["line_count"]).numerator,
                             (upper / problem["line_count"]).denominator])
    return {"schema": "connectplay-extended-dual-periodic-pricing-wrapper-v1",
        "geometry_index": 1, "tiling": problem["tiling"], "period": problem["period"],
        "policy_count": len(problem["policy_targets"]),
        "result": {"status": "bound_verified" if upper <= 176
                   else "bound_verified_above_threshold", "certificate": certificate},
        "declared_maxima_equal_extended_static_t": finite_maxima == maxima,
        "extended_proof_binding": {
            "input_files": {str(p.resolve()): sha(p) for p in (problem_path, result_path)},
            "problem_semantic_sha256": semantic_sha256(problem), "exact_verification": exact,
            "certificate_semantic_sha256": semantic_sha256(result["certificate"])},
        "all_static_disjoint_pairings_within_each_actual_block_included": True,
        "arbitrary_label_search_is_not_complete": True}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path)
    parser.add_argument("--solve", type=Path)
    parser.add_argument("--seconds", type=float, default=15)
    args = parser.parse_args()
    if args.solve:
        problem = read(args.solve)
        result = propose(problem, seconds=args.seconds, threshold=Fraction(176))
        write(args.output, {"problem_sha256": semantic_sha256(problem), "result": result})
        return
    output = args.output.resolve()
    output.mkdir(parents=True)
    started = monotonic()
    if sha(NATIVE) != NATIVE_SHA:
        raise ValueError("native frozen binary changed")
    matrix = read(INPUT / "matrix.json")
    bindings = {}
    for name, row in matrix["input_files"].items():
        path = INPUT / name
        if sha(path) != row["sha256"] or path.stat().st_size != row["bytes"]:
            raise ValueError("prepared source changed")
        bindings[str(path.resolve())] = sha(path)
    sources = [source_identity(*[(INPUT / row[role]["path"]).read_bytes()
                for role in ("release", "pool", "verification")], row["expected"])
               for row in matrix["sources"]]
    write(output / "source-identities.json", sources)
    source_files = sorted({Path(module.__file__).resolve()
        for module in tuple(sys.modules.values()) if getattr(module, "__file__", None)
        and Path(module.__file__).resolve().is_relative_to(ROOT / "src/connectplay")})
    source_files += [Path(__file__).resolve(), ROOT / "tools/verify_static_pairing_lp.py"]
    for path in source_files:
        write(output / "source" / path.relative_to(ROOT), path.read_bytes())
        bindings[str(path.resolve())] = sha(path)
    bindings[str(NATIVE.resolve())] = NATIVE_SHA
    for path in (BASE / "problem.json.gz", BASE / "solved-v1/result.json",
                 INPUT / "matrix.json"):
        bindings[str(path.resolve())] = sha(path)
    write(output / "source-manifest.json", bindings)
    mappings = {}
    for case in matrix["cases"]:
        rows = (INPUT / case["native_input"]["path"]).read_text().splitlines()
        mappings[(case["source_index"], case["kind"])] = [list(map(int, line.split()))
                                                                        for line in rows[-1152:]]
    known = (ROOT / "certificates/defense-arbitrary-label-v1/first-component-release-v1"
             / "verification.json")
    if known.exists():
        extra = read(known)["transport_report"]
        if extra["source"]["source_certificate_sha256"] != sources[0]["source_certificate_sha256"]:
            raise ValueError("known seed belongs to another full proof")
        for kind in range(2):
            mappings[(0, kind)].append(extra["permutation"])
        write(output / "known-seed-verification.json", known.read_bytes())
    problem = read(BASE / "problem.json.gz")
    baseline = read(BASE / "solved-v1/result.json")
    if baseline["problem_sha256"] != semantic_sha256(problem):
        raise ValueError("baseline dual has another input")
    result = baseline["result"]
    seen = {tuple(sorted(t)) for t in problem["policy_targets"]}
    all_added, rounds, last_bound_count = [], [], None
    for number in range(7):
        if monotonic() - started >= 115:
            break
        folder = output / f"round-{number:03d}"
        folder.mkdir()
        problem_path = folder / "problem.json.gz"
        write(problem_path, problem)
        geometry = verify_geometry(problem)
        write(folder / "geometry-verification.json", geometry)
        if number:
            seconds = min(15, max(1, 110 - (monotonic() - started)))
            command = [sys.executable, str(Path(__file__).resolve()), "--solve", str(problem_path),
                       "--output", str(folder / "result.json"), "--seconds", str(seconds)]
            with (folder / "lp.log").open("x") as log:
                process = subprocess.Popen(command, stdout=log, stderr=subprocess.STDOUT)
                try:
                    process.wait(timeout=min(30, max(1, 118 - (monotonic() - started))))
                except subprocess.TimeoutExpired:
                    process.kill()
                    process.wait()
            if process.returncode or not (folder / "result.json").exists():
                break
            value = read(folder / "result.json")
            if value["problem_sha256"] != semantic_sha256(problem):
                raise ValueError("LP returned another problem")
            result = value["result"]
        else:
            write(folder / "result.json", baseline)
        if result["certificate"] is None:
            break
        record = wrapper(problem, result, problem_path, folder / "result.json")
        write(folder / "periodic-bound.json", record)
        last_bound_count = len(problem["policy_targets"])
        print(json.dumps({"round": number, "bound": record["result"]["certificate"]["upper_bound"],
            "policy_count": last_bound_count, "wrapper": str(folder / "periodic-bound.json")}),
            flush=True)
        if number == 6 or monotonic() - started > 100:
            break
        bound_raw = (folder / "periodic-bound.json").read_bytes()

        def price(case, folder=folder, bound_raw=bound_raw, number=number):
            index, kind = case["source_index"], case["kind"]
            dest = folder / case["name"]
            dest.mkdir()
            question = make_question(bound_raw, kind, sources[index]["source_targets"], index)
            verify_question(question, bound_raw, sources[index]["source_targets"])
            write(dest / "question.json", question)
            write(dest / "native-input.txt", native_input(24, question["source_targets"],
                  question["lines"], mappings[(index, kind)]))
            command = [str(NATIVE), "--search", str(dest / "native-input.txt"), "0.5",
                       "1000000", str(case["random_seed"] + number * 1000),
                       str(question["threshold"])]
            try:
                process = subprocess.run(command, capture_output=True, timeout=5)
            except subprocess.TimeoutExpired as error:
                write(dest / "native.jsonl", error.stdout or b"")
                return None
            write(dest / "native.jsonl", process.stdout)
            write(dest / "native.stderr", process.stderr)
            if process.returncode:
                return None
            proposals = [json.loads(line) for line in process.stdout.splitlines()]
            if (not proposals or proposals[-1]["event"] not in
                    ("threshold_proposal", "budget_exhausted")):
                raise ValueError("native has no valid bounded final record")
            verified = verify_proposal(question, proposals[-1], sources[index])
            write(dest / "verification.json", verified)
            mappings[(index, kind)].append(verified["permutation"])
            return {"source_index": index, "kind": kind, "verification": verified,
                    "path": str(dest / "verification.json"),
                    "sha256": sha(dest / "verification.json")}

        with ThreadPoolExecutor(max_workers=4) as pool:
            candidates = list(pool.map(price, matrix["cases"]))
        added = []
        for candidate in candidates:
            if candidate is None or not candidate["verification"]["threshold_reached"]:
                continue
            family = candidate["verification"]["targets"]
            identity = tuple(sorted(family))
            if identity in seen:
                continue
            seen.add(identity)
            for kind in problem["kinds"]:
                signature = sum(1 << i for i, mask in enumerate(kind["line_masks"])
                                if any(target & mask == target for target in family))
                kind["policy_signatures"].append(signature)
            problem["policy_targets"].append(family)
            problem["literal_ability_count"] += 1
            candidate["policy_index"] = len(problem["policy_targets"]) - 1
            problem.setdefault("verified_arbitrary_transport_additions", []).append(candidate)
            added.append(candidate)
        write(folder / "added.json", added)
        all_added.extend(added)
        rounds.append({"round": number, "added": len(added), "priced_cases": len(candidates)})
        print(json.dumps(rounds[-1]), flush=True)
        if not added:
            break
    for path, expected in bindings.items():
        if sha(Path(path)) != expected:
            raise ValueError("source changed during bounded loop")
    write(output / "summary.json", {"rounds": rounds, "added_columns": len(all_added),
        "final_policy_count": len(problem["policy_targets"]),
        "last_bound_policy_count": last_bound_count,
        "last_bound_covers_final": last_bound_count == len(problem["policy_targets"]),
        "seconds": monotonic() - started, "all_label_bijections_closed": False,
        "new_game_search_performed": False, "positive_global_defense_claimed": False})
    write(output / "final-policy-targets.json", problem["policy_targets"])


if __name__ == "__main__":
    main()
