"""Partition unfinished independent cases while preserving their original identities."""

import json
from dataclasses import asdict

from connectplay.block_grouped import decode_tiling
from connectplay.policy_recombine import repeat_geometry


def pending_partitions(matrix, completed):
    cases = matrix["cases"]
    if [row["case_index"] for row in cases] != list(range(len(cases))):
        raise ValueError("original matrix case IDs are not complete and ordered")
    if len(completed) != len(set(completed)) or not set(completed).issubset(range(len(cases))):
        raise ValueError("completed case IDs are duplicate or outside the original matrix")
    pending = [row for row in cases if row["case_index"] not in set(completed)]
    by_geometry = {}
    for row in pending:
        by_geometry.setdefault(row["geometry_index"], []).append(row)
    partitions = []
    for geometry_index, rows in by_geometry.items():
        pattern = [row["period"] for row in rows]
        if partitions and partitions[-1]["periods"] == pattern:
            part = partitions[-1]
        else:
            part = {"part_index": len(partitions), "periods": pattern,
                    "geometry_indices": [], "original_case_ids": []}
            partitions.append(part)
        part["geometry_indices"].append(geometry_index)
        part["original_case_ids"].extend(row["case_index"] for row in rows)
    flattened = [index for part in partitions for index in part["original_case_ids"]]
    if sorted(flattened) != [row["case_index"] for row in pending]:
        raise ValueError("partitioning changed the unfinished scope")
    return partitions


def bind_original_case(row, local_index, partition, matrix, parent):
    if local_index not in range(len(partition["original_case_ids"])):
        raise ValueError("local result has no planned original case ID")
    original_id = partition["original_case_ids"][local_index]
    expected = matrix["cases"][original_id]
    local_geometry, local_period = divmod(local_index, len(partition["periods"]))
    period = partition["periods"][local_period]
    original_geometry = partition["geometry_indices"][local_geometry]
    if (original_geometry != expected["geometry_index"] or period != expected["period"]
            or row["geometry_index"] != local_geometry or row["period"] != period
            or row["name"] != expected["name"] or row["k"] != parent["k"]):
        raise ValueError("result does not match its original matrix identity")
    tiling, _ = repeat_geometry(decode_tiling(parent["tiling"]), *period)
    if json.dumps(row["tiling"], sort_keys=True) != json.dumps(asdict(tiling), sort_keys=True):
        raise ValueError("result changed the physical geometry from its bound parent")
    return {"original_case_id": original_id, "original_geometry_index": original_geometry,
            "part_index": partition["part_index"], "local_case_index": local_index,
            "name": expected["name"], "period": period}
