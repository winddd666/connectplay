"""Exact finite quotients for local defenses on lattice translation tilings."""

import hashlib
import json
from dataclasses import dataclass
from itertools import product

import z3

from connectplay.block_search import CoverProblem, replay_search_certificate
from connectplay.game import DIRECTIONS
from connectplay.lattice_shape_scope import residue

COVER_PROBLEM_SCHEMA_V1 = "connectplay-lattice-cover-problem-v1"
COVER_PROBLEM_SCHEMA = "connectplay-lattice-cover-problem-v2"
COVER_RESULT_SCHEMA = "connectplay-lattice-cover-search-result-v1"


def digest(value):
    return hashlib.sha256(
        json.dumps(value, sort_keys=True, separators=(",", ":")).encode()
    ).hexdigest()


@dataclass(frozen=True)
class LatticeTiling:
    cells: tuple[tuple[int, int], ...]
    lattice: tuple[int, int, int]
    kind_period: tuple[int, int] = (1, 1)

    def __post_init__(self):
        a, b, c = self.lattice
        p, q = self.kind_period
        if (len(self.cells) != 12 or len(set(self.cells)) != 12
                or any(len(point) != 2 or any(type(value) is not int for value in point)
                       for point in self.cells)
                or type(a) is not int or type(b) is not int or type(c) is not int
                or a < 1 or c < 1 or not 0 <= b < a or a * c != 12
                or type(p) is not int or type(q) is not int or p < 1 or q < 1
                or len({residue(point, self.lattice) for point in self.cells}) != 12):
            raise ValueError("invalid twelve-cell lattice tiling")

    @property
    def size(self):
        return len(self.cells)

    @classmethod
    def from_dict(cls, data):
        if set(data) != {"cells", "lattice", "kind_period"}:
            raise ValueError("invalid lattice tiling fields")
        return cls(tuple(tuple(point) for point in data["cells"]),
                   tuple(data["lattice"]), tuple(data["kind_period"]))

    def locate(self, point):
        by_residue = {
            residue(cell, self.lattice): (index, cell)
            for index, cell in enumerate(self.cells)
        }
        index, representative = by_residue[residue(point, self.lattice)]
        a, b, c = self.lattice
        dy = point[1] - representative[1]
        n = dy // c
        m = (point[0] - representative[0] - b * n) // a
        if (representative[0] + a * m + b * n,
                representative[1] + c * n) != point:
            raise ValueError("lattice owner reconstruction failed")
        p, q = self.kind_period
        kind = (m % p) * q + n % q
        return (m, n), kind, index

    def intersection_classes(self, k):
        if type(k) is not int or k < 1:
            raise ValueError("line length must be positive")
        a, b, c = self.lattice
        p, q = self.kind_period
        result = []
        for tile_m, tile_n, start_cell, direction in product(
                range(p), range(q), self.cells, DIRECTIONS):
            start = (start_cell[0] + a * tile_m + b * tile_n,
                     start_cell[1] + c * tile_n)
            dx, dy = direction
            parts = {}
            for offset in range(k):
                tile, kind, cell = self.locate(
                    (start[0] + offset * dx, start[1] + offset * dy)
                )
                key = tile, kind
                parts[key] = parts.get(key, 0) | 1 << cell
            result.append(tuple(sorted({(kind, mask) for (_, kind), mask in parts.items()
                                        if mask.bit_count() >= 2})))
        if len(result) != 48 * p * q:
            raise ValueError("lattice quotient line count differs")
        return result

    def window_intersections(self, k, window):
        """Return lines whose every protectable tile intersection lies in a patch."""
        if type(k) is not int or k < 1:
            raise ValueError("line length must be positive")
        p, q = self.kind_period
        if (not isinstance(window, (tuple, list)) or not window
                or any(not isinstance(point, (tuple, list)) or len(point) != 2
                       or any(type(value) is not int for value in point)
                       for point in window)):
            raise ValueError("lattice window must list tile coordinates")
        tiles = tuple(sorted(tuple(point) for point in window))
        if (len(set(tiles)) != len(tiles)
                or any(not 0 <= m < p or not 0 <= n < q for m, n in tiles)):
            raise ValueError("lattice window tiles differ from the kind rectangle")
        tile_set = set(tiles)
        kinds = {tile: tile[0] * q + tile[1] for tile in tiles}
        templates = set()
        for start, direction in product(self.cells, DIRECTIONS):
            parts = {}
            for offset in range(k):
                point = (start[0] + offset * direction[0],
                         start[1] + offset * direction[1])
                tile, _, index = self.locate(point)
                parts[tile] = parts.get(tile, 0) | 1 << index
            template = tuple(sorted(
                (tile, mask) for tile, mask in parts.items()
                if mask.bit_count() >= 2
            ))
            if not template:
                return [()]
            templates.add(template)
        result = set()
        for template in templates:
            for source_tile, _ in template:
                for destination in tiles:
                    delta = (destination[0] - source_tile[0],
                             destination[1] - source_tile[1])
                    translated = tuple(
                        ((tile[0] + delta[0], tile[1] + delta[1]), mask)
                        for tile, mask in template
                    )
                    if all(tile in tile_set for tile, _ in translated):
                        result.add(tuple(sorted(
                            (kinds[tile], mask) for tile, mask in translated
                        )))
        return sorted(result)


def make_lattice_cover_problem(tiling, k, seed_cores, *, source=None, window=None):
    if not isinstance(tiling, LatticeTiling) or type(k) is not int or k < 2:
        raise ValueError("invalid lattice cover geometry")
    if window is not None:
        window = tuple(sorted(tuple(point) for point in window))
    lines = (tiling.intersection_classes(k) if window is None
             else tiling.window_intersections(k, window))
    pool = {item for line in lines for item in line}
    cores = list(seed_cores)
    kind_count = tiling.kind_period[0] * tiling.kind_period[1]
    for core in cores:
        if (set(core) != {"kind", "kinds", "targets", "attack", "checked_states",
                          "source_result_sha256"}
                or not isinstance(core["kinds"], list) or not core["kinds"]
                or core["kinds"] != sorted(set(core["kinds"]))
                or core["kind"] != core["kinds"][0]
                or any(type(kind) is not int or not 0 <= kind < kind_count
                       for kind in core["kinds"])
                or not core["targets"]
                or any((kind, target) not in pool
                       for kind in core["kinds"] for target in core["targets"])):
            raise ValueError("invalid reusable lattice attack core")
    problem = {
        "schema": COVER_PROBLEM_SCHEMA,
        "tiling": {"cells": [list(point) for point in tiling.cells],
                   "lattice": list(tiling.lattice),
                   "kind_period": list(tiling.kind_period)},
        "k": k,
        "line_classes": len(lines),
        "target_variables": len(pool),
        "seed_cores": cores,
        "window": None if window is None else [list(point) for point in window],
        "source": {} if source is None else source,
    }
    problem["problem_sha256"] = digest(problem)
    verify_lattice_cover_problem(problem)
    return problem


def verify_lattice_cover_problem(problem):
    schema = problem.get("schema")
    if (schema not in {COVER_PROBLEM_SCHEMA_V1, COVER_PROBLEM_SCHEMA}
            or problem.get("problem_sha256") != digest(
                {key: value for key, value in problem.items() if key != "problem_sha256"}
            )):
        raise ValueError("lattice cover problem identity differs")
    tiling = LatticeTiling.from_dict(problem["tiling"])
    if schema == COVER_PROBLEM_SCHEMA_V1:
        if "window" in problem:
            raise ValueError("legacy lattice problem cannot contain a window")
        window = None
    else:
        if "window" not in problem:
            raise ValueError("lattice problem omits its window scope")
        window = problem["window"]
    lines = (tiling.intersection_classes(problem["k"]) if window is None
             else tiling.window_intersections(problem["k"], window))
    pool = {item for line in lines for item in line}
    if (len(lines) != problem["line_classes"]
            or len(pool) != problem["target_variables"]):
        raise ValueError("lattice cover problem geometry differs")
    kinds = list(range(tiling.kind_period[0] * tiling.kind_period[1]))
    claimed_sources = set(
        problem.get("source", {}).get("capacity_results", {}).values()
    )
    for core in problem["seed_cores"]:
        if (set(core) != {"kind", "kinds", "targets", "attack", "checked_states",
                          "source_result_sha256"}
                or not isinstance(core["kinds"], list) or not core["kinds"]
                or core["kinds"] != sorted(set(core["kinds"]))
                or core["kind"] != core["kinds"][0]
                or any(type(kind) is not int or kind not in kinds
                       for kind in core["kinds"])
                or not isinstance(core["targets"], list) or not core["targets"]
                or len(set(core["targets"])) != len(core["targets"])
                or type(core["checked_states"]) is not int
                or core["checked_states"] < 1
                or (claimed_sources
                    and core["source_result_sha256"] not in claimed_sources)
                or any((kind, target) not in pool
                       for kind in core["kinds"] for target in core["targets"])):
            raise ValueError("stored lattice attack core differs")
        count = replay_search_certificate(
            tiling.size, core["targets"], core["attack"], defender=False
        )
        if count != core["checked_states"]:
            raise ValueError("stored lattice attack replay count differs")
    return tiling


def verify_lattice_result(result):
    tiling = LatticeTiling.from_dict(result["tiling"])
    problem = CoverProblem(
        tiling,
        result["k"],
        timeout_ms=30_000,
        triple_forks=result.get("triple_forks", False),
        centered_forks=result.get("centered_forks", False),
        forcing_forks=result.get("forcing_forks", False),
        window=result.get("window"),
    )
    if (len(problem.lines) != result["line_classes"]
            or len(problem.pool) != result["target_variables"]):
        raise ValueError("lattice geometry counts or scope differ")
    for core in result["cores"]:
        count = replay_search_certificate(
            tiling.size, core["targets"], core["attack"], defender=False
        )
        if count != core["checked_states"]:
            raise ValueError("lattice attack replay count differs")
        kinds = core.get("kinds", [core["kind"]])
        if (not kinds or len(set(kinds)) != len(kinds) or core["kind"] not in kinds
                or any(not 0 <= kind < tiling.kind_period[0] * tiling.kind_period[1]
                       for kind in kinds)):
            raise ValueError("invalid lattice attack block types")
        for kind in kinds:
            problem.exclude(kind, core["targets"])
    status = result["status"]
    if status.startswith("excluded_"):
        if problem.solver.check() != z3.unsat:
            raise ValueError("lattice exclusion constraints are not unsatisfiable")
    elif status == "candidate":
        selected = {}
        for certificate in result["certificates"]:
            if certificate["kind"] in selected:
                raise ValueError("duplicate lattice block type")
            checked = replay_search_certificate(
                tiling.size, certificate["targets"], certificate["defense"], defender=True
            )
            if checked != certificate["checked_states"]:
                raise ValueError("lattice defense replay count differs")
            selected[certificate["kind"]] = certificate["targets"]
        if (set(selected) != set(range(tiling.kind_period[0] * tiling.kind_period[1]))
                or not all(any(target & mask == target
                               for kind, mask in line for target in selected.get(kind, ()))
                           for line in problem.lines)):
            raise ValueError("lattice candidate does not cover every line")
    elif not status.startswith("unknown_"):
        raise ValueError("invalid lattice result status")
    return {"verified": True, "status": status,
            "attack_states": sum(core["checked_states"] for core in result["cores"]),
            "defense_states": sum(certificate["checked_states"]
                                  for certificate in result.get("certificates", []))}


def verify_lattice_search_result(result):
    if (result.get("schema") != COVER_RESULT_SCHEMA
            or result.get("problem_sha256") != result.get("problem", {}).get("problem_sha256")):
        raise ValueError("lattice search result identity differs")
    problem = result["problem"]
    tiling = verify_lattice_cover_problem(problem)
    search = result["search"]
    fixed_false = (
        "triple_forks", "centered_forks", "forcing_forks", "recursive_forks",
        "structural_only",
    )
    if (LatticeTiling.from_dict(search["tiling"]) != tiling
            or search["k"] != problem["k"]
            or search["line_classes"] != problem["line_classes"]
            or search["target_variables"] != problem["target_variables"]
            or search["seed_cores"] != len(problem["seed_cores"])
            or search.get("window") != problem.get("window")
            or any(search.get(name) is not False for name in fixed_false)
            or search["cores"][:search["seed_cores"]] != problem["seed_cores"]):
        raise ValueError("lattice search changed its frozen problem")
    return verify_lattice_result(search)
