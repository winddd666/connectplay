"""Replay refined local answers and account for every original geometry occurrence."""

import argparse
import gzip
import hashlib
import json
from collections import Counter
from pathlib import Path

from connectplay.block_search import replay_local


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("refinement", type=Path)
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("audit output must be new")
    raw = (args.root / "unresolved-local.json").read_bytes()
    frontier = json.loads(raw)
    summary = json.loads((args.refinement / "summary.json").read_text())
    if hashlib.sha256(raw).hexdigest() != summary["frontier_sha256"]:
        raise ValueError("refinement frontier mismatch")
    original, expected = {}, set()
    for path in sorted((args.root / "remote/results").glob("case-*/result.json.gz")):
        data = path.read_bytes()
        case = path.parent.name
        original[case] = json.loads(gzip.decompress(data))
        if (case in frontier["parents"]
                and hashlib.sha256(data).hexdigest() != frontier["parents"][case]):
            raise ValueError("original result digest mismatch")
        expected.update((case, trial["index"]) for trial in original[case]["trials"]
                        if trial["status"] == "unknown")
    statuses, seen, counts, pending = {}, set(), Counter(), []
    for index, question in enumerate(frontier["questions"]):
        data = (args.refinement / f"question-{index:02d}.json.gz").read_bytes()
        row = json.loads(gzip.decompress(data))
        entry = summary["results"][index]
        if (row["requested"] != question["targets"] or row["index"] != index
                or row["occurrences"] != question["occurrences"]
                or entry["sha256"] != hashlib.sha256(data).hexdigest()
                or entry["status"] != row["status"]):
            raise ValueError("refined question identity mismatch")
        if row["status"] not in ("unsafe", "safe", "unknown"):
            raise ValueError("invalid refined status")
        if row["status"] != "unknown":
            if not set(row["targets"]).issubset(row["requested"]):
                raise ValueError("refined attack uses extra targets")
            if row["status"] == "safe" and row["targets"] != row["requested"]:
                raise ValueError("incomplete refined defense")
            count = replay_local(24, row["targets"], row["choices"], row["status"] == "safe")
            if count != row["checked_states"]:
                raise ValueError("refinement replay count mismatch")
        else:
            pending.append({**question, "refinement_index": index, "reason": row["reason"]})
        counts[row["status"]] += 1
        for occurrence in question["occurrences"]:
            key = occurrence["case"], occurrence["index"]
            if key in seen or key not in expected:
                raise ValueError("duplicate or unexpected original occurrence")
            seen.add(key)
            trial = original[key[0]]["trials"][key[1]]
            if trial["requested"] != question["targets"]:
                raise ValueError("deduplication changed a local game")
            statuses[key] = row["status"]
    if seen != expected or dict(counts) != summary["counts"]:
        raise ValueError("incomplete refinement accounting")
    totals, direct, replacements, cases = Counter(), Counter(), Counter(), []
    for case, row in original.items():
        observed = Counter()
        for trial in row["trials"]:
            status = statuses.get((case, trial["index"]), trial["status"])
            observed[status] += 1
            (direct if trial["removed"] is None else replacements)[status] += 1
        totals.update(observed)
        cases.append({"case": case, "name": row["name"], "counts": observed})
    report = {"questions": counts, "updated_occurrences": totals, "direct_additions": direct,
              "one_pair_replacements": replacements, "cases": cases,
              "remaining_questions": pending, "frontier_sha256": hashlib.sha256(raw).hexdigest()}
    args.output.write_text(json.dumps(report, indent=2) + "\n")
    concise = {k: v for k, v in report.items() if k not in ("cases", "remaining_questions")}
    print(json.dumps(concise))


if __name__ == "__main__":
    main()
