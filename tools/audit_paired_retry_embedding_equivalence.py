"""Differentially check the optimized paired-retry embedding predicate."""

from __future__ import annotations

import argparse
import hashlib
import json
import random
from itertools import permutations
from pathlib import Path


def atom_counts(targets: tuple[int, ...]) -> tuple[int, ...]:
    counts = [0] * (1 << len(targets))
    union = 0
    for target in targets:
        union |= target
    while union:
        point = union & -union
        union -= point
        code = sum(1 << index for index, target in enumerate(targets) if target & point)
        counts[code] += 1
    return tuple(counts[1:])


def canonical_incidence(targets: tuple[int, ...]) -> tuple[int, ...]:
    return min(
        atom_counts(tuple(targets[index] for index in order))
        for order in permutations(range(len(targets)))
    )


def has_embedding(pool: tuple[int, ...], abstract: tuple[int, ...], canonical: bool) -> bool:
    expected = canonical_incidence(abstract) if canonical else atom_counts(abstract)
    candidates = {
        index: tuple(mask for mask in pool if mask.bit_count() == abstract[index].bit_count())
        for index in range(len(abstract))
    }
    intersections = {
        (left, right): (abstract[left] & abstract[right]).bit_count()
        for left in range(len(abstract))
        for right in range(left)
    }

    def extend(assigned: dict[int, int]) -> bool:
        if len(assigned) == len(abstract):
            actual = tuple(assigned[index] for index in range(len(abstract)))
            observed = canonical_incidence(actual) if canonical else atom_counts(actual)
            return observed == expected
        choices = []
        for index in range(len(abstract)):
            if index in assigned:
                continue
            viable = tuple(
                mask
                for mask in candidates[index]
                if mask not in assigned.values()
                and all(
                    (mask & old_mask).bit_count()
                    == intersections[max(index, old_index), min(index, old_index)]
                    for old_index, old_mask in assigned.items()
                )
            )
            choices.append((len(viable), index, viable))
        _, index, viable = min(choices)
        for mask in viable:
            assigned[index] = mask
            if extend(assigned):
                return True
            del assigned[index]
        return False

    return extend({})


def random_family(generator: random.Random, count: int, cells: int) -> tuple[int, ...]:
    masks = set()
    while len(masks) < count:
        mask = generator.randrange(1, 1 << cells)
        masks.add(mask)
    return tuple(masks)


def remap(mask: int, mapping: tuple[int, ...]) -> int:
    moved = 0
    for old, new in enumerate(mapping):
        if mask >> old & 1:
            moved |= 1 << new
    return moved


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--seed", type=int, default=20260906)
    args = parser.parse_args()
    if args.output.exists():
        parser.error("output must be new")
    generator = random.Random(args.seed)
    trials = {2: 200, 3: 200, 4: 160, 5: 100, 6: 40}
    counts = {}
    total = positives = 0
    for target_count, repetitions in trials.items():
        local_positive = 0
        for index in range(repetitions):
            abstract = random_family(generator, target_count, 7)
            if index % 2 == 0:
                destinations = list(range(10))
                generator.shuffle(destinations)
                mapping = tuple(destinations[:7])
                pool_items = {remap(mask, mapping) for mask in abstract}
                while len(pool_items) < target_count + 2:
                    pool_items.add(generator.randrange(1, 1 << 10))
                pool = tuple(pool_items)
            else:
                pool = random_family(generator, target_count + 2, 10)
            old = has_embedding(pool, abstract, canonical=True)
            new = has_embedding(pool, abstract, canonical=False)
            if old != new:
                raise ValueError(
                    f"predicate mismatch at target_count={target_count}, index={index}"
                )
            local_positive += int(old)
        counts[str(target_count)] = {
            "trials": repetitions,
            "positive": local_positive,
            "negative": repetitions - local_positive,
        }
        total += repetitions
        positives += local_positive
    report = {
        "schema": "connectplay-paired-retry-embedding-equivalence-audit-v1",
        "verified": True,
        "seed": args.seed,
        "counts": counts,
        "trials": total,
        "positive": positives,
        "negative": total - positives,
        "old_predicate": "canonical incidence at every complete assignment",
        "new_predicate": "labelled atom counts after backtracking assigns every target label",
        "reason": (
            "The backtracking enumerates the target bijection itself, so a labelled "
            "atom-count equality accepts exactly the same embedded incidence types without "
            "enumerating a second target permutation at each leaf."
        ),
    }
    args.output.parent.mkdir(parents=True)
    raw = (json.dumps(report, indent=2, sort_keys=True) + "\n").encode()
    args.output.write_bytes(raw)
    print(json.dumps({"verified": True, "sha256": hashlib.sha256(raw).hexdigest(), **report}))


if __name__ == "__main__":
    main()
