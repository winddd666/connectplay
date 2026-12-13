"""Prune an existing residual defense DAG at exact potential64 leaves.

This conversion never searches for replacement moves. The original residual
proof is independently replayed first; the new proof is independently replayed
after pruning. Every retained winning choice is identical to its source row.
"""

import hashlib
import json
from time import monotonic

from connectplay.block_residual import FORMAT as SOURCE_FORMAT
from connectplay.block_residual import replay_residual
from connectplay.wide_residual import FORMAT, potential_safe, replay_wide_residual


def json_digest(value):
    """Canonical JSON digest without materializing a second giant JSON string."""
    digest = hashlib.sha256()
    encoder = json.JSONEncoder(sort_keys=True, separators=(",", ":"), ensure_ascii=True)
    pending = bytearray()
    for fragment in encoder.iterencode(value):
        pending.extend(fragment.encode())
        if len(pending) >= 65536:
            digest.update(pending)
            pending.clear()
    digest.update(pending)
    return digest.hexdigest()


def normalize_masks(edges):
    """Bit-mask normalization, independently checked by the set-based replayer."""
    minimal = []
    for edge in sorted(set(edges), key=lambda item: (item.bit_count(), item)):
        if not any(other & edge == other for other in minimal):
            minimal.append(edge)
    active = 0
    for edge in minimal:
        active |= edge
    original_bits = []
    while active:
        bit = active & -active
        original_bits.append(bit)
        active ^= bit
    return tuple(sorted(sum(1 << index for index, bit in enumerate(original_bits) if edge & bit)
                        for edge in minimal))


def compress_residual_certificate(size, targets, certificate, *, expected_states=None):
    """Return an independently checked defense and source-bound measurements.

    All source choices, including branches subsequently pruned, must form a
    valid old proof. An attack certificate is outside this safe-only converter.
    """
    if (not isinstance(certificate, dict) or certificate.get("format") != SOURCE_FORMAT
            or certificate.get("defender") is not True):
        raise ValueError("potential compression needs a residual-v1 defense certificate")
    if expected_states is not None and (type(expected_states) is not int or expected_states < 1):
        raise ValueError("expected source state count must be a positive integer")
    started = monotonic()
    source_states = replay_residual(size, targets, certificate, True)
    source_replay_seconds = monotonic() - started
    if expected_states is not None and source_states != expected_states:
        raise ValueError("source independent replay count differs from the bound input")
    source_digest = json_digest(certificate)
    target_digest = json_digest(list(targets))
    choices = {(row[0], tuple(row[1])): row[2] for row in certificate["choices"]}
    seen, retained = set(), set()
    potential_leaves = 0
    opponent_moves = neutral_moves = 0

    def visit(empty_count, edges):
        nonlocal potential_leaves, opponent_moves, neutral_moves
        key = empty_count, edges
        if key in seen:
            return
        seen.add(key)
        if not edges:
            return
        if edges[0] == 0 or empty_count <= 0:
            raise ValueError("source defense reaches a completed target during conversion")
        if potential_safe(empty_count, edges):
            potential_leaves += 1
            return
        active = 0
        for edge in edges:
            active |= edge
        if active.bit_count() > empty_count:
            raise ValueError("too many active cells in shortened residual proof")
        maker_turn = empty_count % 2 == 0
        if maker_turn:
            moves = [index for index in range(active.bit_length()) if active & (1 << index)]
            if active.bit_count() < empty_count:
                moves.append(-1)
                neutral_moves += 1
            opponent_moves += len(moves)
        else:
            if key not in choices:
                raise ValueError("source proof is missing a retained winning choice")
            retained.add(key)
            moves = [choices[key]]
        for move in moves:
            bit = 0 if move == -1 else 1 << move
            after = (tuple(edge & ~bit for edge in edges) if maker_turn
                     else tuple(edge for edge in edges if not edge & bit))
            visit(empty_count - 1, normalize_masks(after))

    started = monotonic()
    visit(size, normalize_masks(targets))
    rows = [[row[0], list(row[1]), row[2]] for row in certificate["choices"]
            if (row[0], tuple(row[1])) in retained]
    result = {"format": FORMAT, "size": size, "targets": list(targets),
              "defender": True, "choices": rows}
    conversion_seconds = monotonic() - started
    started = monotonic()
    checked = replay_wide_residual(size, targets, result, True)
    new_replay_seconds = monotonic() - started
    if checked != len(seen) or len(rows) != len(retained):
        raise ValueError("independent shortened proof replay differs from converter traversal")
    return result, {
        "source_format": SOURCE_FORMAT, "output_format": FORMAT,
        "source_certificate_sha256": source_digest, "source_targets_sha256": target_digest,
        "output_certificate_sha256": json_digest(result),
        "source_checked_states": source_states, "source_choice_rows": len(choices),
        "checked_states": checked, "retained_choice_rows": len(rows),
        "potential_leaves": potential_leaves, "enumerated_opponent_moves": opponent_moves,
        "enumerated_neutral_moves": neutral_moves,
        "source_replay_seconds": source_replay_seconds, "conversion_seconds": conversion_seconds,
        "output_replay_seconds": new_replay_seconds,
        "all_retained_choices_unchanged": True, "source_independently_replayed": True,
        "output_independently_replayed": True, "game_search_calls": 0,
    }
