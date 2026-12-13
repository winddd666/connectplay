"""Disjoint periodic unions of two base blocks, with compositional safety witnesses."""

from dataclasses import asdict, dataclass

from connectplay.block_search import BandTiling, LocalGame, replay_local


@dataclass(frozen=True)
class GroupedTiling:
    base: BandTiling
    columns: int
    bands: int
    groups: tuple[tuple[tuple[int, int], tuple[int, int]], ...]

    def __post_init__(self):
        if (self.columns < 1 or self.bands < 1
                or self.columns % self.base.column_period
                or self.bands % len(self.base.signs)):
            raise ValueError("group periods must preserve base geometry and strategy kinds")
        residues = []
        for group in self.groups:
            if len(group) != 2:
                raise ValueError("each joint unit must contain two base blocks")
            for x, y in group:
                residues.append((x % self.columns, y % self.bands))
        if (len(residues) != self.columns * self.bands
                or len(set(residues)) != len(residues)):
            raise ValueError("groups must partition base-block residues exactly once")

    @property
    def size(self):
        return 2 * self.base.size

    @property
    def kind_count(self):
        return len(self.groups)

    @property
    def period(self):
        return self.columns * self.base.width, self.bands * len(self.base.profile)

    def locate(self, point):
        (x, y), _, index = self.base.locate(point)
        residue = x % self.columns, y % self.bands
        for kind, group in enumerate(self.groups):
            for slot, (gx, gy) in enumerate(group):
                if (gx % self.columns, gy % self.bands) == residue:
                    return ((x - gx) // self.columns, (y - gy) // self.bands, kind), kind, (
                        slot * self.base.size + index)
        raise AssertionError("uncovered base block")

    def unlocate(self, tile, index):
        cx, cy, kind = tile
        if kind not in range(self.kind_count) or index not in range(self.size):
            raise ValueError("invalid joint cell")
        slot, cell = divmod(index, self.base.size)
        gx, gy = self.groups[kind][slot]
        return self.base.unlocate((cx * self.columns + gx, cy * self.bands + gy), cell)

    @classmethod
    def from_dict(cls, data):
        return cls(BandTiling.from_dict(data["base"]), data["columns"], data["bands"],
                   tuple(tuple(tuple(point) for point in group) for group in data["groups"]))


def decode_tiling(data):
    return GroupedTiling.from_dict(data) if "groups" in data else BandTiling.from_dict(data)


def verify_local_certificate(size, targets, certificate, defender):
    """Reuse a replay only for an identical complete proof and local-game identity."""
    from connectplay.block_proof_cache import cached_replay

    return cached_replay(size, targets, certificate, defender, _verify_local_certificate_uncached)


def _verify_local_certificate_uncached(size, targets, certificate, defender):
    """Replay either the original labelled policy or an exact residual game DAG."""
    if isinstance(certificate, dict):
        if certificate.get("format") == "component-local-defense-v1":
            if (not defender or certificate.get("defender") is not True
                    or certificate.get("size") != size
                    or not isinstance(certificate.get("targets"), list)
                    or not isinstance(certificate.get("proof"), dict)
                    or not isinstance(certificate["proof"].get("targets"), list)):
                raise ValueError("component certificate identity mismatch")
            requested = LocalGame(size, targets).targets
            if (LocalGame(size, certificate["targets"]).targets != requested
                    or LocalGame(size, certificate["proof"]["targets"]).targets != requested):
                raise ValueError("component certificate target mismatch")
            return verify_defense(size, certificate["proof"])
        from connectplay.block_residual import replay_residual

        return replay_residual(size, targets, certificate, defender)
    return replay_local(size, targets, certificate, defender)


def verify_defense(size, cert):
    """A partition witness proves safety without enumerating interleavings.

    Each component is even and answers only attacks in that component, so its
    local move counts stay balanced. Once all its targets are blocked, any empty
    reply in the same component is legal and preserves the invariant.
    """
    if "components" not in cert:
        count = verify_local_certificate(size, cert["targets"], cert["defense"], True)
    else:
        occupied, protected = set(), []
        count = 0
        for component in cert["components"]:
            cells = component["cells"]
            if (not cells or len(cells) % 2 or len(set(cells)) != len(cells)
                    or occupied.intersection(cells) or any(c not in range(size) for c in cells)):
                raise ValueError("invalid defense component partition")
            occupied.update(cells)
            child = component["certificate"]
            visits = verify_local_certificate(len(cells), child["targets"], child["defense"], True)
            if visits != child["checked_states"]:
                raise ValueError("component replay count mismatch")
            count += visits
            for target in child["targets"]:
                protected.append(sum(1 << cells[i] for i in range(len(cells)) if target >> i & 1))
        if occupied != set(range(size)):
            raise ValueError("components do not cover the local board")
        if any(t <= 0 or t >> size or not any(p & t == p for p in protected)
               for t in cert["targets"]):
            raise ValueError("component policies do not protect requested targets")
    if count != cert["checked_states"]:
        raise ValueError("defense replay count mismatch")
    return count


def compose_base_defenses(tiling, base_certificates):
    selected = {cert["kind"]: cert for cert in base_certificates}
    result = []
    for kind, group in enumerate(tiling.groups):
        targets, components = [], []
        for slot, tile in enumerate(group):
            point = tiling.base.unlocate(tile, 0)
            _, base_kind, _ = tiling.base.locate(point)
            cert = selected[base_kind]
            offset = slot * tiling.base.size
            components.append({"cells": list(range(offset, offset + tiling.base.size)),
                               "certificate": cert})
            targets.extend(t << offset for t in cert["targets"])
        cert = {"kind": kind, "targets": sorted(targets), "components": components,
                "checked_states": sum(c["certificate"]["checked_states"] for c in components)}
        verify_defense(tiling.size, cert)
        result.append(cert)
    return result


def audit_geometry(tiling):
    """Enumerate coordinates independently using base unlocate and group endpoints."""
    points = {}
    for cx in range(-1, 2):
        for cy in range(-1, 2):
            for kind, group in enumerate(tiling.groups):
                for slot, (gx, gy) in enumerate(group):
                    tile = cx * tiling.columns + gx, cy * tiling.bands + gy
                    for index in range(tiling.base.size):
                        point = tiling.base.unlocate(tile, index)
                        expected = (cx, cy, kind), kind, slot * tiling.base.size + index
                        if point in points or tiling.locate(point) != expected:
                            raise ValueError("overlap or inconsistent grouping")
                        points[point] = expected
                        if tiling.unlocate(expected[0], expected[2]) != point:
                            raise ValueError("grouped coordinate round trip failed")
    px, py = tiling.period
    for x in range(-px, 2 * px):
        for y in range(-py, 2 * py):
            tile, kind, index = tiling.locate((x, y))
            if tiling.unlocate(tile, index) != (x, y):
                raise ValueError("point lost at group boundary")
            for dx, dy, tx, ty in ((px, 0, 1, 0), (0, py, 0, 1)):
                moved, mkind, mindex = tiling.locate((x + dx, y + dy))
                if moved != (tile[0] + tx, tile[1] + ty, tile[2]) or (mkind, mindex) != (
                        kind, index):
                    raise ValueError("invalid rectangular period")
    connected = []
    for kind in range(tiling.kind_count):
        cells = {tiling.unlocate((0, 0, kind), index) for index in range(tiling.size)}
        reached = {min(cells)}
        pending = list(reached)
        while pending:
            x, y = pending.pop()
            for point in ((x + 1, y), (x - 1, y), (x, y + 1), (x, y - 1)):
                if point in cells and point not in reached:
                    reached.add(point)
                    pending.append(point)
        connected.append(reached == cells)
    return {"tiling": asdict(tiling), "enumerated_joint_cells": len(points),
            "period": list(tiling.period), "kinds": tiling.kind_count,
            "edge_connected": connected}
