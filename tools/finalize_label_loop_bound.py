"""Freeze the three audited transported families and propose one final dual."""

import argparse
import gzip
import hashlib
import json
from fractions import Fraction
from pathlib import Path

from audit_label_column_generation import image
from export_static_pairing_bound import export_record
from verify_static_pairing_lp import verify_geometry

from connectplay.static_pairing_lp import check_dual, semantic_sha256
from connectplay.static_pairing_lp_grid import propose_secondary

ROOT = Path(__file__).resolve().parents[1]


def write(path, value):
    raw = (json.dumps(value, indent=2) + "\n").encode()
    with path.open("xb") as stream:
        stream.write(gzip.compress(raw, mtime=0) if path.suffix == ".gz" else raw)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("geometry", type=int, choices=(0, 1))
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True)
    bindings = {}

    def read(path, expected=None):
        raw = path.read_bytes()
        sha = hashlib.sha256(raw).hexdigest()
        if expected is not None and sha != expected:
            raise ValueError("input bytes changed")
        bindings[str(path.resolve())] = sha
        return json.loads(gzip.decompress(raw) if path.suffix == ".gz" else raw)

    audited = read(
        ROOT
        / "certificates/defense-arbitrary-label-loop-independent-v1"
        / "secondary-control-v1/problem.json.gz",
        "e8c7b5393711bce0f3e10592a237de00758fefe6dfecc7c8ecf4ee6d38fd652c",
    )
    audit = read(
        ROOT / "certificates/defense-arbitrary-label-loop-independent-v1/completed-v1/audit.json",
        "6a18c1885956e1b91344a2a69eed079410e132761908ad3ae71c907c0f76b5af",
    )
    if audit["verified"] is not True:
        raise ValueError("prior loop has no independent complete audit")
    third_path = (
        ROOT
        / "certificates/defense-arbitrary-label-loop-v1/g1-secondary-probe-v1"
        / "source-000-kind-1/verification.json"
    )
    third = read(third_path, "5c89d13770dccee6b709f9974fbfc397b68b734b0ef9e5a1b0df5f8b7440a832")
    if (
        third["verified"] is not True
        or third["source"]["source_certificate_sha256"]
        != "0223095ff83c42779d72033dd2f28110fe26a8b11cce16fb171574087a29a826"
        or image(third["source"]["source_targets"], third["permutation"]) != third["targets"]
        or third["source"]
        != audited["verified_arbitrary_transport_additions"][0]["verification"]["source"]
    ):
        raise ValueError("third complete source identity or exact bijection differs")
    parent = (
        ROOT
        / "certificates/defense-static-pairing-lp-v1/round11017-v1"
        / f"geometry-{args.geometry:03d}/problem.json.gz"
    )
    expected = (
        "3f1627229fa80d41f4fbc2ec5e5a711120b1f9d0df545b2bc3e1f9f2567b5212",
        "d876818bac6e970857eaa2ab48e893d7b3c3d6cd11043f3ef2548b18c6c4c83c",
    )[args.geometry]
    problem = read(parent, expected)
    additions = audited["verified_arbitrary_transport_additions"] + [
        {
            "source_index": 0,
            "kind": 1,
            "verification": third,
            "path": str(third_path),
            "sha256": bindings[str(third_path.resolve())],
            "policy_index": 11019,
        }
    ]
    families = [row["verification"]["targets"] for row in additions]
    if audited["policy_targets"] != problem["policy_targets"] + families[:2]:
        raise ValueError("base geometry target order is not the audited cumulative universe")
    if len({tuple(f) for f in families}) != 3 or any(
        f in problem["policy_targets"] for f in families
    ):
        raise ValueError("three novel cumulative families required")
    for family in families:
        problem["policy_targets"].append(family)
        for kind in problem["kinds"]:
            signature = sum(
                1 << i
                for i, mask in enumerate(kind["line_masks"])
                if any(target & mask == target for target in family)
            )
            kind["policy_signatures"].append(signature)
    problem["literal_ability_count"] += 3
    problem["verified_arbitrary_transport_additions"] = additions
    problem["final_cumulative_input_bindings"] = bindings
    geometry = verify_geometry(problem)
    write(args.output / "problem.json.gz", problem)
    write(
        args.output / "input-verification.json",
        {
            "verified": True,
            "policy_count": 11020,
            "geometry": geometry,
            "input_files": bindings,
            "source_proofs_replayed_here": False,
        },
    )
    proposal = propose_secondary(problem, threshold=Fraction(176), seconds=10)
    if proposal["certificate"] is None:
        write(args.output / "unknown.json", proposal)
        raise ValueError("bounded numerical proposal produced no exact certificate")
    exact = check_dual(problem, proposal["certificate"])
    write(
        args.output / "result.json",
        {"problem_sha256": semantic_sha256(problem), "result": proposal},
    )
    wrapper = export_record(args.output / "problem.json.gz", args.output / "result.json")
    write(args.output / "periodic-bound.json", wrapper)
    write(
        args.output / "cold-verification.json",
        {"verified": True, "geometry": geometry, "exact": exact},
    )
    files = [
        "tools/finalize_label_loop_bound.py",
        "tools/audit_label_column_generation.py",
        "tools/export_static_pairing_bound.py",
        "tools/verify_static_pairing_lp.py",
        "src/connectplay/static_pairing_lp.py",
        "src/connectplay/static_pairing_lp_highs.py",
        "src/connectplay/static_pairing_lp_grid.py",
    ]
    sources = {}
    for name in files:
        raw = (ROOT / name).read_bytes()
        frozen = args.output / "source" / name
        frozen.parent.mkdir(parents=True, exist_ok=True)
        with frozen.open("xb") as stream:
            stream.write(raw)
        sources[name] = hashlib.sha256(raw).hexdigest()
    write(args.output / "source-manifest.json", sources)
    print(
        json.dumps(
            {
                "geometry": args.geometry,
                "path": str(args.output / "periodic-bound.json"),
                "sha256": hashlib.sha256(
                    (args.output / "periodic-bound.json").read_bytes()
                ).hexdigest(),
                "upper": wrapper["result"]["certificate"]["upper_bound"],
                "pricing": wrapper["pricing"],
            }
        ),
        flush=True,
    )


if __name__ == "__main__":
    main()
