"""Shared attack cores and exact finite-library controls for boundary experiments."""

from itertools import product
from time import monotonic

import z3

from connectplay.block_grouped import verify_defense, verify_local_certificate
from connectplay.block_search import LocalGame, SearchLimit
from connectplay.boundary_extension import covered_ids, partial_record, physical_lines


def family_implies_attack(core, targets):
    """Avoiding all smaller requested targets would also avoid every core target."""
    return all(any(target & edge == target for target in targets) for edge in core)


def lifted_attack_clause(variables, kind, core):
    """Forbid every represented family that entails this independently proved attack."""
    obligations = [z3.Or([variable for (candidate_kind, target), variable in variables.items()
                           if candidate_kind == kind and target & edge == target])
                   for edge in core]
    return z3.Not(z3.And(obligations))


def verified_attack(size, targets, proof, checked_states=None):
    count = verify_local_certificate(size, targets, proof, False)
    if checked_states is not None and checked_states != count:
        raise ValueError("shared boundary attack replay count mismatch")
    return {"targets": list(LocalGame(size, targets).targets), "attack": proof,
            "checked_states": count}


def minimize_attack(size, attack, *, game_factory, max_states=50_000, local_seconds=0.1,
                    seconds=5, proof_states=5_000_000, proof_seconds=10):
    """Remove long tasks first; only a fully replayed final core becomes evidence."""
    started = monotonic()
    deadline = started + seconds
    core = list(LocalGame(size, attack["targets"]).targets)
    calls = unknown = 0
    for target in sorted(core, key=lambda mask: (-mask.bit_count(), mask)):
        if monotonic() >= deadline:
            break
        trial = [edge for edge in core if edge != target]
        game = game_factory(size, trial, max_states,
                            deadline=min(deadline, monotonic() + local_seconds))
        calls += 1
        try:
            if not game.safe():
                core = trial
        except SearchLimit:
            unknown += 1
    if set(core) == set(attack["targets"]):
        result = verified_attack(size, attack["targets"], attack["attack"],
                                 attack["checked_states"])
    else:
        game = game_factory(size, core, proof_states, deadline=monotonic() + proof_seconds)
        try:
            result = verified_attack(size, core, game.certificate(False))
        except SearchLimit:
            # Retain the already available original proof if final core generation times out.
            result = verified_attack(size, attack["targets"], attack["attack"],
                                     attack["checked_states"])
            unknown += 1
    return result, {"original_targets": len(attack["targets"]),
                    "core_targets": len(result["targets"]),
                    "calls": calls, "unknown": unknown, "seconds": monotonic() - started,
                    "order": "longest_first", "minimality_claim": False}


def minimize_pool(size, attacks, *, game_factory, seconds=300, on_core=None):
    unique = {tuple(LocalGame(size, attack["targets"]).targets): attack for attack in attacks}
    ordered = sorted(unique, key=lambda targets: (len(targets), targets))
    cores = []
    started = monotonic()
    stats = {"source_attacks": len(attacks), "unique_families": len(unique),
             "processed": 0, "already_implied": 0, "minimization_calls": 0,
             "minimization_unknown": 0}
    for identity in ordered:
        if monotonic() - started >= seconds:
            break
        stats["processed"] += 1
        if any(family_implies_attack(core["targets"], identity) for core in cores):
            stats["already_implied"] += 1
            continue
        core, metadata = minimize_attack(size, unique[identity], game_factory=game_factory,
                                          seconds=min(5, seconds - (monotonic() - started)))
        stats["minimization_calls"] += metadata["calls"]
        stats["minimization_unknown"] += metadata["unknown"]
        cores.append(core)
        if on_core:
            on_core(core, metadata)
    stats.update(
        seconds=monotonic() - started, unique_cores=len(cores),
        source_families_implied=sum(any(family_implies_attack(core["targets"], targets)
                                       for core in cores) for targets in unique),
        source_families_exact_supersets=sum(any(set(core["targets"]) <= set(targets)
                                                for core in cores) for targets in unique),
    )
    return cores, stats


def verified_library(size, certificates, *, on_verified=None):
    unique = {}
    for certificate in certificates:
        identity = tuple(LocalGame(size, certificate["targets"]).targets)
        unique.setdefault(identity, certificate)
    result = []
    for identity in sorted(unique):
        certificate = unique[identity]
        started = monotonic()
        verify_defense(size, certificate)
        result.append(certificate)
        if on_verified:
            on_verified({"index": len(result) - 1, "targets": list(identity),
                         "checked_states": certificate["checked_states"],
                         "seconds": monotonic() - started})
    return result


def footprint_frontier(tiling, k, certificates):
    """Retain every maximal two-kind footprint, preferring cheaper equal proofs.

    Substitution by a dominating footprint preserves any set of required physical
    lines. This reduction is specific to this geometry and does not discard the
    original source proofs from their archives.
    """
    lines = physical_lines(tiling, k)
    footprints = [tuple(sum(1 << index for index in covered_ids(
        lines, [{**certificate, "kind": kind}])) for kind in range(2))
        for certificate in certificates]
    order = sorted(range(len(certificates)), key=lambda index: (
        certificates[index]["checked_states"], len(certificates[index]["targets"]), index))
    position = {index: rank for rank, index in enumerate(order)}

    def dominates(first, second):
        return all(a & b == b for a, b in zip(footprints[first], footprints[second], strict=True))

    retained = [index for index in order if not any(
        other != index and dominates(other, index)
        and (footprints[other] != footprints[index] or position[other] < position[index])
        for other in order)]
    discarded = []
    for index in range(len(certificates)):
        if index in retained:
            continue
        witness = next(other for other in retained if dominates(other, index))
        discarded.append({"source_index": index, "dominating_source_index": witness,
                          "source_targets": certificates[index]["targets"],
                          "source_footprints": [str(mask) for mask in footprints[index]],
                          "dominating_footprints": [str(mask) for mask in footprints[witness]]})
    return [certificates[index] for index in retained], {
        "source_policy_occurrences": len(certificates), "retained_source_indices": retained,
        "discarded": discarded, "scope": "same geometry, both strategy kinds, any required lines",
    }


def exact_recombine(tiling, k, library, required_by_name, *, partial_factory=partial_record):
    """Enumerate all two-kind assignments, retaining each seed's physical gains."""
    if tiling.column_period != 2 or len(tiling.signs) != 1 or tiling.shared:
        raise ValueError("exact boundary recombination requires exactly two strategy kinds")
    if not library:
        raise ValueError("empty boundary strategy library")
    lines = physical_lines(tiling, k)
    footprints = [[sum(1 << index for index in covered_ids(
        lines, [{**certificate, "kind": kind}])) for certificate in library] for kind in range(2)]
    required = {name: sum(1 << index for index in set(indices))
                for name, indices in required_by_name.items()}
    if any(any(type(index) is not int or not 0 <= index < len(lines) for index in indices)
           for indices in required_by_name.values()):
        raise ValueError("invalid physical gain index")
    best = {name: None for name in required}
    for first, second in product(range(len(library)), repeat=2):
        footprint = footprints[0][first] | footprints[1][second]
        score = footprint.bit_count()
        for name, gains in required.items():
            if footprint & gains == gains and (best[name] is None or score > best[name][0]):
                best[name] = score, first, second
    result = {}
    for name, selection in best.items():
        if selection is None:
            result[name] = {"status": "infeasible_within_library", "required_line_ids":
                            required_by_name[name], "assignments_checked": len(library) ** 2}
            continue
        score, first, second = selection
        partial = partial_factory(tiling, k, [{**library[first], "kind": 0},
                                            {**library[second], "kind": 1}])
        if partial["coverage"]["covered"] != score:
            raise ValueError("exact library score disagrees with physical line replay")
        actual_ids = covered_ids(lines, partial["certificates"])
        if not set(required_by_name[name]) <= actual_ids:
            raise ValueError("exact library assignment loses required gains")
        result[name] = {"status": "optimal_within_library", "best": partial,
                        "choices": [first, second], "required_line_ids": required_by_name[name],
                        "assignments_checked": len(library) ** 2, "library_size": len(library)}
    return result
