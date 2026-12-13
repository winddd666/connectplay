"""Bind a quiet-budget certificate to an external instance and replay it."""

import argparse
import hashlib
import json
from pathlib import Path

from connectplay.quiet_budget import replay_refutation


def binding(path):
    data = path.read_bytes()
    return {"path": str(path), "sha256": hashlib.sha256(data).hexdigest(), "bytes": len(data)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("instance", type=Path)
    parser.add_argument("proof", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    instance = json.loads(args.instance.read_text())
    proof = json.loads(args.proof.read_text())
    checked = replay_refutation(proof, instance["board_size"], instance["raw_targets"],
                                instance["quiet_budget"])
    report = {"schema": "connectplay-quiet-budget-refutation-audit-v1", **checked,
              "instance": binding(args.instance), "proof": binding(args.proof),
              "verifier": binding(Path("src/connectplay/quiet_budget.py")),
              "audit_tool": binding(Path(__file__))}
    with args.output.open("x") as stream:
        json.dump(report, stream, indent=2, sort_keys=True)
        stream.write("\n")
    print(json.dumps(report, sort_keys=True))


if __name__ == "__main__":
    main()
