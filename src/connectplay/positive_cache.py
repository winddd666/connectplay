"""Exact safe-state hints extracted from fully replayed positive proof DAGs.

Only Breaker-choice states are stored. A hint is never a new certificate leaf:
the consuming native solver must expand its continuation and the final ordinary
potential64 proof must be independently replayed without consulting this cache.
"""

from collections import Counter
from time import monotonic

from connectplay.wide_residual import FORMAT, _validated_targets, replay_wide_residual

CACHE_FORMAT = "connectplay-positive-residual-cache-v1"
TEXT_MAGIC = "CONNECTPLAY_POSITIVE_CACHE_V1"
MAX_ROWS = 1_999_999
MAX_TOTAL_EDGES = 64_000_000


def validate_entries(entries, *, max_rows=MAX_ROWS):
    """Check syntax/identity only; this does NOT prove that entries are safe."""
    if not isinstance(entries, list) or len(entries) > min(max_rows, MAX_ROWS):
        raise ValueError("positive cache row limit exceeded")
    seen, total_edges = set(), 0
    for row in entries:
        if not isinstance(row, (list, tuple)) or len(row) != 3:
            raise ValueError("invalid positive cache row")
        count, edges, move = row
        if type(count) is not int or not 1 <= count <= 63 or count % 2 != 1:
            raise ValueError("positive cache must use exact odd empty_count")
        if not isinstance(edges, (list, tuple)) or not 1 <= len(edges) <= 10_000:
            raise ValueError("invalid positive cache target family")
        canonical = _validated_targets(count, edges)
        if not canonical or tuple(edges) != canonical:
            raise ValueError("positive cache state is not minimal and densely labelled")
        key = count, canonical
        if key in seen:
            raise ValueError("duplicate positive cache state")
        seen.add(key)
        active = 0
        for edge in edges:
            active |= edge
        if type(move) is not int or not (
            (0 <= move < count and active & (1 << move))
            or (move == -1 and active.bit_count() < count)
        ):
            raise ValueError("positive cache reply is unavailable")
        total_edges += len(edges)
        if total_edges > MAX_TOTAL_EDGES:
            raise ValueError("positive cache edge limit exceeded")
    return {"rows": len(entries), "total_edges": total_edges,
            "counts_by_empty_count": dict(sorted(Counter(row[0] for row in entries).items()))}


def build_positive_cache(certificates, *, max_rows=MAX_ROWS, progress=None):
    """Replay every complete source and retain every row's proven alternatives.

    Different winning replies at the same exact state are compatible: each
    has a winning continuation in its source DAG. Empty counts strictly fall,
    so mixing such choices cannot create cycles. The selected reply is the
    smallest integer reply; the provenance keeps every proven alternative.
    """
    if type(max_rows) is not int or not 0 <= max_rows <= MAX_ROWS:
        raise ValueError("invalid positive cache row budget")
    merged, source_reports = {}, []
    for source_index, proof in enumerate(certificates):
        if not isinstance(proof, dict) or proof.get("format") != FORMAT:
            raise ValueError("positive cache requires a potential64 source proof")
        if proof.get("defender") is not True:
            raise ValueError("positive cache source must claim a defense")
        started = monotonic()
        states = replay_wide_residual(proof["size"], proof["targets"], proof, True)
        report = {"source_index": source_index, "verified": True, "size": proof["size"],
                  "targets": proof["targets"], "replayed_states": states,
                  "choice_rows": len(proof["choices"]), "replay_seconds": monotonic() - started}
        source_reports.append(report)
        if progress:
            progress(report)
        # The independent replay also rejects all unreachable rows. Thus each
        # retained row is reached in a complete winning source strategy.
        for count, edges, move in proof["choices"]:
            key = count, tuple(edges)
            alternatives = merged.setdefault(key, {})
            alternatives.setdefault(move, []).append(source_index)
            if len(merged) > max_rows:
                raise ValueError("positive cache row limit exceeded")
    entries, origins = [], []
    for (count, edges), alternatives in sorted(merged.items()):
        entries.append([count, list(edges), min(alternatives)])
        origins.append([[move, indices] for move, indices in sorted(alternatives.items())])
    stats = validate_entries(entries, max_rows=max_rows)
    stats["states_with_alternative_proven_replies"] = sum(len(row) > 1 for row in origins)
    stats["source_choice_occurrences"] = sum(row["choice_rows"] for row in source_reports)
    return {"format": CACHE_FORMAT, "entries": entries, "origins": origins,
            "source_replays": source_reports, "statistics": stats,
            "exact_empty_count_is_part_of_key": True,
            "extra_isomorphisms_used": False, "cache_is_not_a_certificate_leaf": True}


def write_native_cache(path, entries):
    validate_entries(entries)
    with path.open("x") as stream:
        stream.write(f"{TEXT_MAGIC}\n{len(entries)}\n")
        for count, edges, move in entries:
            stream.write(" ".join(map(str, (count, len(edges), move, *edges))) + "\n")


def check_native_cache(path, entries):
    """Compare serialized native hints to the already proof-backed row list."""
    with path.open() as stream:
        if stream.readline().strip() != TEXT_MAGIC:
            raise ValueError("invalid native positive cache header")
        if int(stream.readline()) != len(entries):
            raise ValueError("native positive cache row count mismatch")
        for expected_count, expected_edges, expected_move in entries:
            fields = list(map(int, stream.readline().split()))
            expected = [expected_count, len(expected_edges), expected_move, *expected_edges]
            if fields != expected:
                raise ValueError("native positive cache serialization mismatch")
        if stream.read().strip():
            raise ValueError("trailing native positive cache data")
    return True
