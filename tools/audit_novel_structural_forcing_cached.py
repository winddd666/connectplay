"""Exact atom-incidence cache supplement for the frozen novel auditor.

The public ``audit_triple(task)`` has the same single-task signature and return
value as the frozen auditor.  It changes only clause-incidence validation.
"""

from __future__ import annotations

from collections import Counter
from functools import cache

from tools import audit_novel_structural_forcing_screen as legacy
from tools.audit_paired_structural_forcing import atom_counts, canonical_incidence

_canonical_by_atom_counts: dict[tuple[int, ...], tuple[int, ...]] = {}


def _target_count(counts: tuple[int, ...]) -> int:
    length = len(counts) + 1
    if length < 2 or length & (length - 1):
        raise ValueError("atom-count vector length is not 2^n-1")
    return length.bit_length() - 1


def _permuted_counts(counts: tuple[int, ...], order: tuple[int, ...]) -> tuple[int, ...]:
    size = _target_count(counts)
    if sorted(order) != list(range(size)):
        raise ValueError("target permutation differs")
    answer = [0] * len(counts)
    for old_code, multiplicity in enumerate(counts, 1):
        new_code = sum(
            ((old_code >> old_index) & 1) << new_index
            for new_index, old_index in enumerate(order)
        )
        answer[new_code - 1] = multiplicity
    return tuple(answer)


@cache
def _profile(counts: tuple[int, ...]) -> tuple[tuple[int, ...], tuple[tuple[int, ...], ...]]:
    size = _target_count(counts)
    singles = tuple(
        sum(multiplicity for code, multiplicity in enumerate(counts, 1) if code >> i & 1)
        for i in range(size)
    )
    pairs = tuple(
        tuple(
            sum(
                multiplicity
                for code, multiplicity in enumerate(counts, 1)
                if code >> i & 1 and code >> j & 1
            )
            for j in range(size)
        )
        for i in range(size)
    )
    return singles, pairs


@cache
def _permutation_witness(
    actual: tuple[int, ...], abstract: tuple[int, ...]
) -> tuple[int, ...] | None:
    """Return actual indices in abstract order, with exact final byte equality."""
    if len(actual) != len(abstract):
        return None
    size = _target_count(actual)
    actual_single, actual_pair = _profile(actual)
    abstract_single, abstract_pair = _profile(abstract)
    assigned: dict[int, int] = {}

    def extend() -> tuple[int, ...] | None:
        if len(assigned) == size:
            order = tuple(assigned[index] for index in range(size))
            return order if _permuted_counts(actual, order) == abstract else None
        choices = []
        used = set(assigned.values())
        for abstract_index in range(size):
            if abstract_index in assigned:
                continue
            viable = [
                actual_index
                for actual_index in range(size)
                if actual_index not in used
                and actual_single[actual_index] == abstract_single[abstract_index]
                and all(
                    actual_pair[actual_index][old_actual]
                    == abstract_pair[abstract_index][old_abstract]
                    for old_abstract, old_actual in assigned.items()
                )
            ]
            choices.append((len(viable), abstract_index, viable))
        _, abstract_index, viable = min(choices)
        for actual_index in viable:
            assigned[abstract_index] = actual_index
            answer = extend()
            if answer is not None:
                return answer
            del assigned[abstract_index]
        return None

    return extend()


@cache
def _abstract_signature(abstract: tuple[int, ...]) -> tuple[tuple[int, ...], tuple[int, ...]]:
    raw = atom_counts(abstract)
    return raw, canonical_incidence(abstract)


def incidence_equivalent_cached(actual, abstract) -> bool:
    """Check exact incidence equivalence, caching by atom counts, not cell masks."""
    actual = tuple(actual)
    abstract = tuple(abstract)
    raw_actual = atom_counts(actual)
    raw_abstract, canonical_abstract = _abstract_signature(abstract)
    known = _canonical_by_atom_counts.get(raw_actual)
    if known is not None and known != canonical_abstract:
        return False
    witness = _permutation_witness(raw_actual, raw_abstract)
    if witness is None:
        return False
    # This is the same labelled atom-count equality used by embedding_map.
    # Equality constructs a vertex bijection independently inside every atom.
    if atom_counts(tuple(actual[index] for index in witness)) != raw_abstract:
        raise AssertionError("atom permutation witness failed direct replay")
    _canonical_by_atom_counts.setdefault(raw_actual, canonical_abstract)
    return True


def validate_novel_clauses(rows, types, pool):
    """Drop-in exact replacement for the frozen clause validator."""
    clauses = []
    seen = set()
    by_type = Counter()
    pool_set = set(pool)
    for row in rows:
        if not isinstance(row, list) or len(row) != 2:
            raise ValueError("cold novel compact clause fields differ")
        type_index, target_list = row
        if type(type_index) is not int or type_index not in range(len(types)):
            raise ValueError("cold novel type index differs")
        targets = tuple(target_list)
        key = type_index, targets
        type_row = types[type_index]
        if (
            key in seen
            or tuple(sorted(targets)) != targets
            or len(targets) != type_row["target_count"]
            or len(set(targets)) != len(targets)
            or not set(targets) <= pool_set
            or not incidence_equivalent_cached(
                targets, tuple(type_row["abstract_targets"])
            )
        ):
            raise ValueError("cold novel clause is not an incidence embedding")
        seen.add(key)
        clauses.append(targets)
        by_type[type_row["type_id"]] += 1
    return clauses, dict(sorted(by_type.items()))


def cache_stats() -> dict:
    return {
        "canonical_atom_count_keys": len(_canonical_by_atom_counts),
        "abstract_signatures": _abstract_signature.cache_info()._asdict(),
        "permutation_witnesses": _permutation_witness.cache_info()._asdict(),
        "profiles": _profile.cache_info()._asdict(),
    }


def audit_triple(task):
    """Run the frozen single-case auditor with the exact cached validator."""
    original = legacy.validate_novel_clauses
    legacy.validate_novel_clauses = validate_novel_clauses
    try:
        return legacy.audit_triple(task)
    finally:
        legacy.validate_novel_clauses = original
