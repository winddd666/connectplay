"""Bind structural answers to the old frontier and recombine their verified policies."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.block_coverage import compose_library, line_report, verify_partial
from connectplay.block_grouped import GroupedTiling, verify_defense


def read(path):
    return json.loads(gzip.decompress(path.read_bytes()))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("frontier", type=Path)
    parser.add_argument("answers", type=Path)
    parser.add_argument("original", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seconds", type=float, default=15)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be a new directory")
    args.output.mkdir(parents=True)
    raw = args.frontier.read_bytes()
    frontier = json.loads(raw)
    answers = read(args.answers)
    if answers["frontier_sha256"] != hashlib.sha256(raw).hexdigest():
        raise ValueError("structural answers use a different frontier")
    if sorted(a["frontier_index"] for a in answers["answers"]) != list(
            range(len(frontier["questions"]))):
        raise ValueError("missing or duplicate structural answer")
    originals = {path.parent.name: read(path)
                 for path in sorted(args.original.glob("case-*/result.json.gz"))}
    inherited = [c for result in originals.values() for c in result["baseline"]["certificates"]]
    strategies, occurrences, deltas = [], set(), []
    for answer in answers["answers"]:
        question = frontier["questions"][answer["frontier_index"]]
        if (answer["requested"] != question["targets"]
                or answer["occurrences"] != question["occurrences"]
                or answer["certificate"]["targets"] != question["targets"]):
            raise ValueError("structural question mapping changed")
        for name in ("certificate", "expanded_certificate"):
            verify_defense(frontier["size"], answer[name])
        cert = answer["expanded_certificate"]
        strategies.append(cert)
        for occurrence in question["occurrences"]:
            key = occurrence["case"], occurrence["index"]
            if key in occurrences:
                raise ValueError("duplicate original trial")
            occurrences.add(key)
            parent = originals[key[0]]
            trial = parent["trials"][key[1]]
            if trial["requested"] != question["targets"] or trial["status"] != "unknown":
                raise ValueError("structural answer does not match an original unknown")
            tiling = GroupedTiling.from_dict(parent["tiling"])
            revised = [{**cert, "kind": trial["kind"]} if c["kind"] == trial["kind"] else c
                       for c in parent["baseline"]["certificates"]]
            coverage = line_report(tiling, parent["k"], revised)
            deltas.append({"case": key[0], "index": key[1],
                           "frontier_index": answer["frontier_index"],
                           "before": parent["baseline"]["coverage"]["covered"],
                           "after": coverage["covered"], "total": coverage["total"]})
    library = [*inherited, *strategies]
    rows = []
    for case, parent in originals.items():
        if parent["k"] != 7:
            continue
        tiling = GroupedTiling.from_dict(parent["tiling"])
        result = compose_library(tiling, 7, library, max_seconds=args.seconds)
        verify_partial(result)
        archive = gzip.compress(json.dumps(result, separators=(",", ":")).encode(), mtime=0)
        (args.output / f"{case}.json.gz").write_bytes(archive)
        row = {"case": case, "name": parent["name"], "status": result["status"],
               "library_size": result["library_size"],
               "covered": result["coverage"]["covered"], "total": result["coverage"]["total"],
               "sha256": hashlib.sha256(archive).hexdigest()}
        rows.append(row)
        print(json.dumps(row), flush=True)
    archive = gzip.compress(json.dumps({"size": 24, "certificates": strategies},
                                       separators=(",", ":")).encode(), mtime=0)
    (args.output / "new-library.json.gz").write_bytes(archive)
    report = {"frontier_sha256": hashlib.sha256(raw).hexdigest(),
              "answers_sha256": hashlib.sha256(args.answers.read_bytes()).hexdigest(),
              "questions_proven_safe": len(strategies), "occurrences_proven_safe": len(occurrences),
              "single_replacement_deltas": deltas,
              "delta_counts": dict(Counter(str(d["after"] - d["before"]) for d in deltas)),
              "recombined": rows,
              "scope": "finite verified policy library only"}
    (args.output / "audit.json").write_text(json.dumps(report, indent=2) + "\n")


if __name__ == "__main__":
    main()
