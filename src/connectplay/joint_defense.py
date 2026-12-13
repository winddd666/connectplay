"""Bounded joint-block repair trials; every accepted answer carries a replay witness."""

import json
from dataclasses import asdict
from time import monotonic

from connectplay.block_coverage import line_report, verify_partial
from connectplay.block_grouped import (
    GroupedTiling,
    audit_geometry,
    verify_defense,
    verify_local_certificate,
)
from connectplay.block_search import SearchLimit


def repair_trials(tiling, k, certificates):
    selected = {c["kind"]: c["targets"] for c in certificates}
    gaps = line_report(tiling, k, certificates)["gaps"]
    half = tiling.base.size
    low = (1 << half) - 1
    joint = {(p["kind"], p["mask"]) for gap in gaps for p in gap["parts"]
             if p["mask"] & low and p["mask"] >> half}
    # Larger intersections offer more response choices, an ordering heuristic only.
    joint = sorted(joint, key=lambda item: (-item[1].bit_count(), item))
    rows = [{"kind": kind, "added": mask, "removed": None} for kind, mask in joint]
    for kind, mask in joint:
        for old in selected[kind]:
            if old.bit_count() == 2 and old & mask:
                rows.append({"kind": kind, "added": mask, "removed": old})
    return rows


def run_trial(size, requested, *, game_factory, max_states, seconds):
    deadline = monotonic() + seconds
    game = game_factory(size, requested, max_states, deadline=deadline)
    stage = "solve"
    safe = None
    try:
        safe = game.safe()
        if not safe:
            core = list(game.targets)
            for target in core.copy():
                if monotonic() >= deadline - min(2, seconds / 3):
                    break
                smaller = [t for t in core if t != target]
                child = game_factory(size, smaller, min(max_states, 100_000), deadline=deadline)
                try:
                    child_safe = child.safe()
                except SearchLimit:
                    continue
                if not child_safe:
                    core, game = smaller, child
        stage = "certificate"
        choices = game.certificate(safe)
        checked_targets = requested if safe else list(game.targets)
        count = verify_local_certificate(size, checked_targets, choices, safe)
        return {"status": "safe" if safe else "unsafe", "targets": checked_targets,
                "choices": choices, "checked_states": count}
    except SearchLimit as error:
        return {"status": "unknown", "stage": stage, "oracle_verdict": safe,
                "reason": str(error)}


def verify_joint(result):
    if result.get("schema") != "connectplay-joint-repair-v1":
        raise ValueError("invalid joint repair schema")
    tiling = GroupedTiling.from_dict(result["tiling"])
    if json.dumps(audit_geometry(tiling), sort_keys=True) != json.dumps(
            result["geometry"], sort_keys=True):
        raise ValueError("joint geometry audit mismatch")
    baseline = result["baseline"]
    if baseline["tiling"] != result["tiling"] or baseline["k"] != result["k"]:
        raise ValueError("baseline geometry mismatch")
    verify_partial(baseline)
    selected = {c["kind"]: c for c in baseline["certificates"]}
    planned = repair_trials(tiling, result["k"], baseline["certificates"])
    if planned != result["planned"]:
        raise ValueError("joint repair scope changed")
    seen = set()
    for trial in result["trials"]:
        index = trial["index"]
        if index not in range(len(planned)) or index in seen:
            raise ValueError("duplicate or invalid joint trial")
        seen.add(index)
        spec = planned[index]
        if any(trial[key] != spec[key] for key in spec):
            raise ValueError("joint repair parameters changed")
        requested = sorted(set([spec["added"], *[t for t in selected[spec["kind"]]["targets"]
                                                if t != spec["removed"]]]))
        if trial["requested"] != requested:
            raise ValueError("joint repair silently changed old targets")
        if trial["status"] == "unknown":
            continue
        if trial["status"] not in ("safe", "unsafe"):
            raise ValueError("invalid joint trial status")
        if not set(trial["targets"]).issubset(requested):
            raise ValueError("attack uses unrequested targets")
        safe = trial["status"] == "safe"
        if safe and trial["targets"] != requested:
            raise ValueError("joint defense does not protect every requested target")
        count = verify_local_certificate(tiling.size, trial["targets"], trial["choices"], safe)
        if count != trial["checked_states"]:
            raise ValueError("joint proof replay mismatch")
        if safe:
            cert = {"kind": spec["kind"], "targets": requested, "defense": trial["choices"],
                    "checked_states": count}
            certs = [c for c in selected.values() if c["kind"] != cert["kind"]] + [cert]
            if line_report(tiling, result["k"], certs) != trial["coverage"]:
                raise ValueError("joint repair coverage mismatch")
    if result["complete"] != (len(seen) == len(planned)):
        raise ValueError("false completed scope")
    if "recombined" in result:
        verify_partial(result["recombined"])
        if (result["recombined"]["tiling"] != result["tiling"]
                or result["recombined"]["k"] != result["k"]):
            raise ValueError("recombined geometry or rules mismatch")


def baseline_report(tiling, k, certificates):
    for cert in certificates:
        verify_defense(tiling.size, cert)
    return {"schema": "connectplay-partial-defense-v1", "tiling": asdict(tiling), "k": k,
            "certificates": certificates, "coverage": line_report(tiling, k, certificates)}
