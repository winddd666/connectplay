"""Check local response-transfer decisions with a second, set-based minimax.

Run .venv/bin/python -m tools.audit_response_transfer from the project root.
No 24-cell strategies are read. Input is the stored gap geometry and target lists.
"""

import gzip
import json
from collections import Counter
from functools import cache
from pathlib import Path

from connectplay.block_coverage import physical_lines
from connectplay.block_grouped import GroupedTiling
from connectplay.block_search import BandTiling
from connectplay.joint_defense import repair_trials
from connectplay.response_transfer import split_options, strength
from tools.review_g7_same_half import additions


def cells(mask):
    return frozenset(i for i in range(mask.bit_length()) if mask & (1 << i))


@cache
def check_game(family):
    # Negative vertices can only be played by White. Each one is private
    # to a single obligation. No minimization or pruning of dominated edges.
    if any(all(v < 0 for v in edge) for edge in family):
        return False
    moves = {v for edge in family for v in edge if v >= 0}
    for b in moves:
        after = frozenset(edge - {b} for edge in family)
        if frozenset() in after:
            return False
        replies = {v for edge in after for v in edge}
        if not any(check_game(frozenset(e for e in after if w not in e)) for w in replies):
            return False
    return True


def check_local(hard, soft=()):
    return check_game(
        frozenset([cells(e) for e in hard] + [cells(e) | {-i} for i, e in enumerate(soft, 1)])
    )


def baseline_test(case):
    base = BandTiling.from_dict(case["tiling"]["base"])
    halves = case["baseline"]["certificates"][0]["components"]
    certs = [dict(kind=i, targets=c["certificate"]["targets"]) for i, c in enumerate(halves)]
    lines = physical_lines(base, 7, certs)
    levels = Counter()
    for row in lines:
        if row["covered"]:
            continue
        counts = Counter()
        for p in row["parts"]:
            hard = certs[p["kind"]]["targets"]
            edge = p["mask"]
            level = strength(hard, (), edge)
            if not check_local(hard):
                raise ValueError("unsafe base")
            if check_local([*hard, edge]):
                expected = "strong"
            else:
                expected = "flexible" if check_local(hard, [edge]) else "tight"
            if level != expected:
                raise ValueError("independent check of gap projection failed")
            counts[level] += 1
        levels[counts["strong"], counts["flexible"]] += 1
    print("phase", base.phases, "lines", len(lines), "gaps by (#strong,#flexible)", levels)


def audit():
    cases = []
    for c in (2, 3, 8, 9):
        with gzip.open(
            f"certificates/defense-joint-v1/remote/results/case-{c:02d}/result.json.gz"
        ) as stream:
            case = json.load(stream)
        if case["planned"] != repair_trials(
            GroupedTiling.from_dict(case["tiling"]), 7, case["baseline"]["certificates"]
        ):
            raise ValueError("case geometry mismatch")
        cases.append(case)
        if c in (2, 8):
            baseline_test(case)

    root = Path("certificates/defense-joint-v2/structure")
    index = json.loads((root / "cooperative-verified-index.json").read_text())
    questions = json.loads((root / "double-gap-frontier.json").read_text())["questions"]
    reps = {
        tuple(questions[i]["targets"]): i
        for i in (x["double_gap_index"] for x in index["certificates"])
    }
    witnessed = set()
    for n in range(7):
        counts = Counter()
        families = {}
        for case in cases:
            for row in additions(case, n):
                families.setdefault(
                    tuple(row["targets"]), (case, row["occurrences"][0]["kind"] if n else 0)
                )
        for family, (case, kind) in sorted(families.items()):
            solution = next(split_options(family, 4095), None)
            if not solution:
                counts["no_contract"] += 1
                continue
            modes, tasks = solution
            counts[modes.count(2)] += 1
            # Reconstruct obligations from original target incidence, independently
            # of the allocation generator. Check the actual projected local games.
            sets = [cells(e) for e in family]
            sides = [frozenset(range(12)), frozenset(range(12, 24))]
            crossing = [e for e in sets if all(e & s for s in sides)]
            assignments = list(zip(crossing, modes, strict=True))
            if any(m not in (0, 1, 2) for m in modes):
                raise ValueError("invalid allocation")
            for i, side in enumerate(sides):
                hard, soft = tasks[i]
                expected = [e for e in sets if e <= side]
                expected.extend(e & side for e, m in assignments if m == i)
                pending = [e & side for e, m in assignments if m == 2]
                if (
                    Counter(map(cells, hard)) != Counter(expected)
                    or Counter(map(cells, soft)) != Counter(pending)
                    or not check_local(hard, soft)
                ):
                    raise ValueError("independent transfer check failed")
            if family in reps:
                witnessed.add(reps[family])
                print("dg", reps[family], "modes", modes)
            if n >= 3 and 2 in modes:
                tiling = GroupedTiling.from_dict(case["tiling"])
                replacement = [
                    dict(kind=c["kind"], targets=family if c["kind"] == kind else c["targets"])
                    for c in case["baseline"]["certificates"]
                ]
                lines = physical_lines(tiling, 7, replacement)
                print(
                    "extra",
                    modes,
                    "physical coverage",
                    sum(r["covered"] for r in lines),
                    len(lines),
                )
        print(n, len(families), counts)
    if witnessed != set(reps.values()) or len(witnessed) != 15:
        raise ValueError("missing representative")
    print("set minimax cache", check_game.cache_info())


if __name__ == "__main__":
    audit()
