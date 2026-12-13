"""Heuristic recombination of independently certified local defense policies.

The tensor backend only proposes policy indices. Integer bitsets cross-check
its scores, and callers reconstruct a partial defense for independent replay.
No local optimum or exhausted restart budget is a global optimality claim.
"""

import random
from dataclasses import asdict, replace
from time import monotonic

from connectplay.block_coverage import line_report, verify_partial
from connectplay.block_grouped import GroupedTiling
from connectplay.block_search import intersections


def kind_count(tiling):
    if isinstance(tiling, GroupedTiling):
        return tiling.kind_count
    return 1 if tiling.shared else len(tiling.signs) * tiling.column_period


def repeat_geometry(tiling, columns, bands):
    """Return a superperiod and the original kind of each new independent kind."""
    if columns < 1 or bands < 1:
        raise ValueError("period multipliers must be positive")
    if columns == bands == 1:
        return tiling, list(range(kind_count(tiling)))
    if isinstance(tiling, GroupedTiling):
        groups, origins = [], []
        for y in range(bands):
            for x in range(columns):
                for kind, group in enumerate(tiling.groups):
                    groups.append(tuple((gx + x * tiling.columns, gy + y * tiling.bands)
                                        for gx, gy in group))
                    origins.append(kind)
        return GroupedTiling(tiling.base, tiling.columns * columns, tiling.bands * bands,
                            tuple(groups)), origins
    expanded = replace(tiling, column_period=tiling.column_period * columns,
                       signs=tiling.signs * bands, phases=tiling.phases * bands, shared=False)
    origins = [0 if tiling.shared else
               (band % len(tiling.signs)) * tiling.column_period + column % tiling.column_period
               for band in range(len(expanded.signs)) for column in range(expanded.column_period)]
    return expanded, origins


def coverage_masks(tiling, k, target_families):
    """One exact integer bitset for each (kind, policy), with one bit per line."""
    if not target_families:
        raise ValueError("a policy library must not be empty")
    lines = intersections(tiling, k)
    masks = [[0 for _ in target_families] for _ in range(kind_count(tiling))]
    for line_index, parts in enumerate(lines):
        for kind, mask in parts:
            for policy, targets in enumerate(target_families):
                if any(target & mask == target for target in targets):
                    masks[kind][policy] |= 1 << line_index
    return masks, len(lines)


def assignment_score(masks, selection):
    if len(selection) != len(masks):
        raise ValueError("one policy is required per kind")
    covered = 0
    for row, policy in zip(masks, selection, strict=True):
        if type(policy) is not int or not 0 <= policy < len(row):
            raise ValueError("invalid policy index")
        covered |= row[policy]
    return covered.bit_count()


class PythonCoordinates:
    def __init__(self, masks, line_count):
        self.masks = masks
        self.line_count = line_count
        self.environment = {"backend": "python", "device": "cpu"}

    def run(self, starts, orders, deadline=None):
        selections = [list(selection) for selection in starts]
        scores = [assignment_score(self.masks, selection) for selection in selections]
        updates = sweeps = 0
        for kinds, policies in orders:
            if deadline is not None and monotonic() >= deadline:
                break
            for kind in kinds:
                for index, selection in enumerate(selections):
                    base = 0
                    for other, policy in enumerate(selection):
                        if other != kind:
                            base |= self.masks[other][policy]
                    best_score, best_policy = scores[index], selection[kind]
                    for policy in policies:
                        score = (base | self.masks[kind][policy]).bit_count()
                        if score > best_score:
                            best_score, best_policy = score, policy
                    if best_score > scores[index]:
                        scores[index], selection[kind] = best_score, best_policy
                        updates += 1
            sweeps += 1
        return selections, scores, {"sweeps": sweeps, "coordinate_updates": updates}


class TorchCoordinates:
    def __init__(self, masks, line_count, *, device="cpu", cpu_threads=1):
        # Torch is optional and never imported by the exact Python backend.
        import torch

        if cpu_threads < 1 or line_count >= 2**24:
            raise ValueError("invalid thread count or float32-exact line count")
        torch.set_num_threads(cpu_threads)
        self.torch, self.device = torch, torch.device(device)
        self.masks, self.line_count = masks, line_count
        self.kinds, self.policies = len(masks), len(masks[0])
        width = (line_count + 7) // 8
        packed = bytearray().join(mask.to_bytes(width, "little") for row in masks for mask in row)
        packed_tensor = torch.frombuffer(packed, dtype=torch.uint8).reshape(
            self.kinds, self.policies, width).to(self.device, dtype=torch.int32)
        shifts = torch.arange(8, device=self.device, dtype=torch.int32)
        values = ((packed_tensor.unsqueeze(-1) >> shifts) & 1).flatten(-2)
        self.weights = values[:, :, :line_count].to(dtype=torch.float32)
        self.environment = {"backend": "torch", "device": str(self.device),
                            "torch_version": torch.__version__, "cpu_threads": cpu_threads}
        if self.device.type == "cuda":
            # Only the explicitly selected visible device is inspected/used.
            self.environment["device_name"] = torch.cuda.get_device_name(self.device)
            torch.backends.cuda.matmul.allow_tf32 = False

    def run(self, starts, orders, deadline=None):
        torch = self.torch
        choices = torch.tensor(starts, device=self.device, dtype=torch.long)
        counts = torch.zeros((len(starts), self.line_count), device=self.device, dtype=torch.int32)
        for kind in range(self.kinds):
            counts += self.weights[kind].index_select(0, choices[:, kind]).to(torch.int32)
        updates = torch.zeros((), device=self.device, dtype=torch.int64)
        sweeps = 0
        with torch.no_grad():
            for kinds, policies in orders:
                if deadline is not None and monotonic() >= deadline:
                    break
                order = torch.tensor(policies, device=self.device, dtype=torch.long)
                for kind in kinds:
                    base = counts - self.weights[kind].index_select(
                        0, choices[:, kind]).to(torch.int32)
                    gains = (base == 0).to(torch.float32) @ self.weights[kind].T
                    proposed = order[gains.index_select(1, order).argmax(dim=1)]
                    best = (base > 0).sum(dim=1) + gains.gather(1, proposed[:, None]).squeeze(1)
                    improve = best > (counts > 0).sum(dim=1)
                    updates += improve.sum()
                    chosen = torch.where(improve, proposed, choices[:, kind])
                    counts = base + self.weights[kind].index_select(0, chosen).to(torch.int32)
                    choices[:, kind] = chosen
                sweeps += 1
        return choices.cpu().tolist(), (counts > 0).sum(dim=1).cpu().tolist(), {
            "sweeps": sweeps, "coordinate_updates": int(updates.item()),
        }


def search_assignments(masks, line_count, *, backend="python", device="cpu", seed=0,
                       restarts=256, batch_size=64, sweeps=4, max_seconds=30,
                       initial=None, cpu_threads=1, on_progress=None):
    if (not masks or not masks[0] or line_count < 1 or restarts < 1 or batch_size < 1 or sweeps < 0
            or max_seconds <= 0 or backend not in ("python", "torch")):
        raise ValueError("invalid policy recombination search configuration")
    if backend == "python" and device != "cpu":
        raise ValueError("the Python backend is CPU-only")
    policy_count = len(masks[0])
    if any(len(row) != policy_count for row in masks):
        raise ValueError("all kinds must use the same policy library")
    if any(mask < 0 or mask >> line_count for row in masks for mask in row):
        raise ValueError("coverage bit outside the declared line classes")
    started = monotonic()
    deadline = started + max_seconds
    rng = random.Random(seed)
    engine = (PythonCoordinates(masks, line_count) if backend == "python" else
              TorchCoordinates(masks, line_count, device=device, cpu_threads=cpu_threads))
    selection = ([0] * len(masks)) if initial is None else list(initial)
    best = assignment_score(masks, selection)
    completed = batches = improvements = coordinate_updates = completed_sweeps = 0

    def snapshot():
        return {"status": "heuristic", "selection": list(selection), "covered": best,
                "total": line_count, "restarts_completed": completed, "batches": batches,
                "improvements": improvements, "coordinate_updates": coordinate_updates,
                "sweeps_completed": completed_sweeps, "seconds": monotonic() - started,
                "environment": engine.environment, "optimality_claim": False}

    if on_progress:
        on_progress(snapshot())
    while completed < restarts and monotonic() < deadline and best < line_count:
        count = min(batch_size, restarts - completed)
        starts = [[rng.randrange(policy_count) for _ in masks] for _ in range(count)]
        starts[0] = list(selection)
        orders = []
        for _ in range(sweeps):
            kinds, policies = list(range(len(masks))), list(range(policy_count))
            rng.shuffle(kinds)
            rng.shuffle(policies)
            orders.append((kinds, policies))
        candidates, scores, statistics = engine.run(starts, orders, deadline)
        # Every tensor proposal is cross-checked using exact integer bitsets.
        for candidate, score in zip(candidates, scores, strict=True):
            if assignment_score(masks, candidate) != score:
                raise ValueError("backend coverage differs from the exact integer score")
            if score > best:
                best, selection = score, list(candidate)
                improvements += 1
        completed += count
        batches += 1
        coordinate_updates += statistics["coordinate_updates"]
        completed_sweeps += statistics["sweeps"]
        if on_progress:
            on_progress(snapshot())
    return snapshot()


def checked_partial(tiling, k, policies, selection, claimed_score=None):
    if len(selection) != kind_count(tiling):
        raise ValueError("one policy is required per geometric kind")
    certificates = []
    for kind, policy in enumerate(selection):
        if type(policy) is not int or not 0 <= policy < len(policies):
            raise ValueError("invalid selected policy index")
        certificates.append({**policies[policy], "kind": kind})
    result = {"schema": "connectplay-partial-defense-v1", "tiling": asdict(tiling), "k": k,
              "certificates": certificates, "coverage": line_report(tiling, k, certificates),
              "status": "heuristic_policy_recombination"}
    if claimed_score is not None and result["coverage"]["covered"] != claimed_score:
        raise ValueError("claimed coverage differs from independent physical line enumeration")
    verify_partial(result)
    return result
