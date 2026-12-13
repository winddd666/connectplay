"""Synthesize finite local safety games on periodic infinite-board partitions.

Coverage is solved by Z3; local games are exact AND/OR searches. Resource
exhaustion always returns unknown. No finite-board draw is used as evidence.
"""

from __future__ import annotations

from dataclasses import asdict, dataclass
from itertools import combinations, product
from time import monotonic

import z3

from connectplay.game import DIRECTIONS, Point


def bits(mask: int):
    while mask:
        bit = mask & -mask
        yield bit
        mask ^= bit


class SearchLimit(Exception):
    pass


class TemplateLimit(SearchLimit):
    pass


@dataclass(frozen=True)
class BandTiling:
    width: int
    profile: tuple[int, ...]
    signs: tuple[int, ...] = (1, -1)
    phases: tuple[int, ...] = (0, 0)
    column_period: int = 1
    shared: bool = False

    def __post_init__(self):
        if self.width < 1 or not self.profile or self.size % 2 or self.column_period < 1:
            raise ValueError("blocks must have positive even size and positive periods")
        if not self.signs or len(self.signs) != len(self.phases):
            raise ValueError("one phase is required for every band")
        if any(s not in (-1, 1) for s in self.signs):
            raise ValueError("band signs must be +1 or -1")

    @property
    def size(self) -> int:
        return self.width * len(self.profile)

    @property
    def period(self) -> Point:
        return self.width * self.column_period, len(self.profile) * len(self.signs)

    def locate(self, point: Point) -> tuple[Point, int, int]:
        x, y = point
        band, row = divmod(y, len(self.profile))
        b = band % len(self.signs)
        sign = self.signs[b]
        column, u = divmod(x - sign * self.profile[row] - self.phases[b], self.width)
        if sign == -1:
            u = self.width - 1 - u
        kind = 0 if self.shared else b * self.column_period + column % self.column_period
        return (column, band), kind, row * self.width + u

    def unlocate(self, tile: Point, index: int) -> Point:
        column, band = tile
        row, u = divmod(index, self.width)
        b = band % len(self.signs)
        if self.signs[b] == -1:
            u = self.width - 1 - u
        return (
            column * self.width + self.signs[b] * self.profile[row] + self.phases[b] + u,
            band * len(self.profile) + row,
        )

    @classmethod
    def from_dict(cls, data: dict) -> BandTiling:
        return cls(
            **{k: tuple(v) if k in ("profile", "signs", "phases") else v for k, v in data.items()}
        )


def intersections(tiling: BandTiling, k: int) -> list[tuple[tuple[int, int], ...]]:
    """Whole line/block intersections; real coordinates, including period boundaries."""
    if k < 1:
        raise ValueError("k must be positive")
    result = []
    px, py = tiling.period
    for x, y, (dx, dy) in product(range(px), range(py), DIRECTIONS):
        parts = {}
        for i in range(k):
            tile, kind, cell = tiling.locate((x + i * dx, y + i * dy))
            key = tile, kind
            parts[key] = parts.get(key, 0) | (1 << cell)
        result.append(
            tuple(
                sorted({(kind, mask) for (_, kind), mask in parts.items() if mask.bit_count() >= 2})
            )
        )
    return result


class LocalGame:
    """Even-size Maker-Breaker game; no horizon approximation or sampled moves."""

    def __init__(self, size: int, targets, max_states: int = 500_000, *, deadline=None):
        if size < 2 or size % 2:
            raise ValueError("local board size must be positive and even")
        self.size = size
        self.full = (1 << size) - 1
        raw = sorted(set(targets), key=lambda t: (t.bit_count(), t))
        if any(t <= 0 or t & ~self.full for t in raw):
            raise ValueError("invalid target")
        self.targets = tuple(t for t in raw if not any(s != t and s & t == s for s in raw))
        self.max_states = max_states
        self.memo: dict[tuple[int, int], bool] = {}
        self.visited = 0
        self.deadline = deadline

    def safe(self, black: int = 0, white: int = 0) -> bool:
        if self.deadline is not None and self.visited % 1024 == 0 and monotonic() >= self.deadline:
            raise TemplateLimit("template time budget exhausted")
        key = black, white
        if key in self.memo:
            return self.memo[key]
        self.visited += 1
        if self.visited > self.max_states:
            raise SearchLimit("local state budget exhausted")
        value = self._safe(black, white)
        self.memo[key] = value
        return value

    def _safe(self, black: int, white: int) -> bool:
        live = [t for t in self.targets if not t & white]
        if not live:
            return True
        if any(t & black == t for t in live):
            return False
        empty = self.full ^ (black | white)
        threats = {t & ~black for t in live if (t & ~black).bit_count() == 1}
        black_turn = black.bit_count() == white.bit_count()
        if (black_turn and threats) or (not black_turn and len(threats) > 1):
            return False
        if not black_turn and threats:
            return self.safe(black, white | next(iter(threats)))
        moves = sorted(
            bits(empty),
            key=lambda b: -sum((self.size + 1) ** (t & black).bit_count() for t in live if t & b),
        )
        if black_turn:
            return all(self.safe(black | b, white) for b in moves)
        return any(self.safe(black, white | b) for b in moves)

    def certificate(self, defender: bool) -> list[list[int]]:
        if self.safe() != defender:
            raise ValueError("wrong certificate side")
        choices = {}
        seen = set()

        def visit(black: int, white: int):
            if (black, white) in seen:
                return
            seen.add((black, white))
            if any(t & black == t for t in self.targets):
                if defender:
                    raise ValueError("unsafe defense")
                return
            if all(t & white for t in self.targets):
                if not defender:
                    raise ValueError("failed attack")
                return
            if defender:
                for b in bits(self.full ^ (black | white)):
                    after = black | b
                    w = next(
                        w for w in bits(self.full ^ (after | white)) if self.safe(after, white | w)
                    )
                    choices[after, white] = w.bit_length() - 1
                    visit(after, white | w)
            else:
                b = next(
                    b for b in bits(self.full ^ (black | white)) if not self.safe(black | b, white)
                )
                choices[black, white] = b.bit_length() - 1
                after = black | b
                if not any(after & t == t for t in self.targets):
                    for w in bits(self.full ^ (after | white)):
                        visit(after, white | w)

        visit(0, 0)
        return [[b, w, m] for (b, w), m in sorted(choices.items())]


def replay_local(size: int, targets: list[int], rows: list[list[int]], defender: bool) -> int:
    """Set-based certificate checker independent of game-search pruning."""
    cells = set(range(size))
    edges = [{i for i in cells if t >> i & 1} for t in targets]
    if any(t <= 0 or t >> size for t in targets):
        raise ValueError("invalid target")
    choices = {}
    for b, w, m in rows:
        if (b, w) in choices or b < 0 or w < 0 or b & w or (b | w) >> size:
            raise ValueError("invalid certificate state")
        if type(m) is not int or m not in cells:
            raise ValueError("invalid certificate move")
        choices[b, w] = m
    seen = set()

    def choice(black, white):
        key = sum(1 << i for i in black), sum(1 << i for i in white)
        move = choices.get(key)
        if move not in cells - black - white:
            raise ValueError("missing or occupied certificate move")
        return move

    def visit(black, white):
        if (black, white) in seen:
            return
        seen.add((black, white))
        if any(e <= black for e in edges):
            if defender:
                raise ValueError("Black completed a local target")
            return
        if all(e & white for e in edges):
            if not defender:
                raise ValueError("attack reached a safe state")
            return
        empty = cells - black - white
        if not empty:
            raise ValueError("unjustified full-board leaf")
        if defender:
            for b in sorted(empty):
                after = black | {b}
                if any(e <= after for e in edges):
                    raise ValueError("Black wins before response")
                w = choice(after, white)
                visit(after, white | {w})
        else:
            b = choice(black, white)
            after = black | {b}
            if not any(e <= after for e in edges):
                for w in sorted(empty - {b}):
                    visit(after, white | {w})

    visit(frozenset(), frozenset())
    return len(seen)


def replay_search_certificate(size, targets, certificate, defender):
    """Replay either certificate format emitted by a LocalGame implementation."""
    if isinstance(certificate, dict):
        from connectplay.wide_residual import FORMAT as WIDE_FORMAT

        if certificate.get("format") == WIDE_FORMAT:
            from connectplay.wide_residual import replay_wide_residual

            return replay_wide_residual(size, targets, certificate, defender)
        from connectplay.block_residual import replay_residual

        return replay_residual(size, targets, certificate, defender)
    return replay_local(size, targets, certificate, defender)


def centered_fork_cores(targets):
    """Find the seven-point and eleven-point obstructions proved in round 4."""
    triples = {t for t in targets if t.bit_count() == 3}
    points = 0
    for target in triples:
        points |= target
    cores = set()
    for center in bits(points):
        pairs = sorted(t ^ center for t in triples if t & center)
        outer = {t for t in triples if not t & center}
        for a, b, c in combinations(pairs, 3):
            if a & b or a & c or b & c:
                continue
            support = a | b | c
            for t in outer:
                if t & support != t or any((t & p).bit_count() != 1 for p in (a, b, c)):
                    continue
                opposite = support ^ t
                if opposite in outer:
                    cores.add(tuple(sorted((a | center, b | center, c | center, t, opposite))))
        wings = set()
        for t in outer:
            crossing = [p for p in pairs if (p & t).bit_count() == 1]
            for a, b in combinations(crossing, 2):
                if not a & b:
                    wings.add((a | b | t, tuple(sorted((a | center, b | center, t)))))
        for (left, a), (right, b) in combinations(sorted(wings), 2):
            if not left & right:
                cores.add(tuple(sorted((*a, *b))))
    return sorted(cores)


def forcing_fork_cores(targets, depth=2):
    """Two forced pair replies followed by a fork, or two forks around a center.

    At each forced step, ignoring the remaining singleton loses immediately.
    Only targets untouched by the forced White replies may justify later steps.
    """
    targets = tuple(sorted(set(targets)))
    cores = set()

    def visit(black, white, used, remaining):
        live = [(t, t & ~black) for t in targets if not t & white]
        pairs = [(t, r) for t, r in live if r.bit_count() == 2]
        for (a, ra), (b, rb) in combinations(pairs, 2):
            if ra != rb and ra & rb:
                cores.add(tuple(sorted(used | {a, b})))
        if not remaining:
            return
        for target, pair in pairs:
            for move in bits(pair):
                visit(black | move, white | (pair ^ move), used | {target}, remaining - 1)

    visit(0, 0, frozenset(), depth)
    triples = [t for t in targets if t.bit_count() == 3]
    centers = 0
    for target in triples:
        centers |= target
    for center in bits(centers):
        wings = []
        for a, b in combinations((t for t in triples if t & center), 2):
            if (a & b).bit_count() == 2:
                wings.append(((a | b) ^ center, (a, b)))
        for (left, a), (right, b) in combinations(wings, 2):
            if not left & right:
                cores.add(tuple(sorted((*a, *b))))
    # Supersets contribute no additional constraint.
    minimal = set()
    for core in sorted(cores, key=lambda c: (len(c), c)):
        if not any(subset in minimal for length in range(1, len(core))
                   for subset in combinations(core, length)):
            minimal.add(core)
    return sorted(minimal)


class CoverProblem:
    def __init__(
        self,
        tiling: BandTiling,
        k: int,
        timeout_ms: int,
        triple_forks: bool = False,
        centered_forks: bool = False,
        forcing_forks: bool = False,
        window: tuple[int, int] | None = None,
    ):
        if window is None:
            provider = getattr(tiling, "intersection_classes", None)
            self.lines = intersections(tiling, k) if provider is None else provider(k)
        else:
            provider = getattr(tiling, "window_intersections", None)
            if provider is None:
                from connectplay.block_windows import window_intersections

                self.lines = window_intersections(tiling, k, window)
            else:
                self.lines = provider(k, window)
        self.pool = sorted({item for line in self.lines for item in line})
        self.variables = {item: z3.Bool(f"g_{item[0]}_{item[1]}") for item in self.pool}
        self.solver = z3.Solver()
        self.solver.set(timeout=timeout_ms, random_seed=0)
        for line in sorted(set(self.lines)):
            self.solver.add(z3.Or([self.variables[item] for item in line]))
        pairs = [item for item in self.pool if item[1].bit_count() == 2]
        for a, b in combinations(pairs, 2):
            if a[0] == b[0] and a[1] & b[1]:
                # Two intersecting protected pairs lose to an immediate fork.
                self.solver.add(z3.Or(z3.Not(self.variables[a]), z3.Not(self.variables[b])))
        if triple_forks:
            for triple in (item for item in self.pool if item[1].bit_count() == 3):
                crossing = [
                    p for p in pairs if p[0] == triple[0] and (p[1] & triple[1]).bit_count() == 1
                ]
                for a, b in combinations(crossing, 2):
                    if not a[1] & b[1]:
                        # Claim the two triple endpoints; their mates force replies,
                        # until the second claim threatens both its pair and the triple.
                        self.solver.add(z3.Or(*(z3.Not(self.variables[p]) for p in (triple, a, b))))
        if centered_forks:
            cache = {}
            for kind in sorted({kind for kind, _ in self.pool}):
                targets = tuple(t for k, t in self.pool if k == kind)
                if targets not in cache:
                    cache[targets] = centered_fork_cores(targets)
                for core in cache[targets]:
                    self.exclude(kind, core)
        if forcing_forks:
            cache = {}
            for kind in sorted({kind for kind, _ in self.pool}):
                targets = tuple(t for k, t in self.pool if k == kind)
                if targets not in cache:
                    cache[targets] = forcing_fork_cores(targets)
                for core in cache[targets]:
                    self.exclude(kind, core)

    def exclude(self, kind: int, targets: list[int]):
        self.solver.add(z3.Or([z3.Not(self.variables[kind, t]) for t in targets]))

    def selection(self) -> dict[int, list[int]]:
        model = self.solver.model()
        selected = {item for item in self.pool if z3.is_true(model.eval(self.variables[item]))}
        # Remove unnecessary targets without further SAT calls.
        for item in sorted(selected, key=lambda p: (p[1].bit_count(), p)):
            remaining = selected - {item}
            if all(any(p in remaining for p in line) for line in self.lines):
                selected = remaining
        result = {}
        for kind, target in sorted(selected):
            result.setdefault(kind, []).append(target)
        return result


def synthesize(
    tiling: BandTiling,
    k: int = 7,
    max_states: int = 500_000,
    max_rounds: int = 100,
    timeout_ms: int = 5000,
    game_factory=LocalGame,
    triple_forks: bool = False,
    centered_forks: bool = False,
    max_seconds: float | None = None,
    forcing_forks: bool = False,
    seed_result: dict | None = None,
    recursive_forks: bool = False,
    structural_only: bool = False,
    window: tuple[int, int] | None = None,
    minimize_states: int | None = None,
) -> dict:
    if minimize_states is not None and minimize_states < 0:
        raise ValueError("minimization state budget must be nonnegative")
    if structural_only and not recursive_forks:
        raise ValueError("structural-only mode requires recursive rules")
    deadline = None if max_seconds is None else monotonic() + max_seconds
    problem = CoverProblem(tiling, k, timeout_ms, triple_forks, centered_forks, forcing_forks,
                           window=window)
    result = {
        "tiling": asdict(tiling),
        "k": k,
        "line_classes": len(problem.lines),
        "target_variables": len(problem.pool),
        "rounds": 0,
        "cores": [],
        "local_calls": 0,
        "local_states": 0,
        "minimize_states": minimize_states,
        "minimize_calls": 0,
        "minimize_limits": 0,
        "triple_forks": triple_forks,
        "centered_forks": centered_forks,
        "forcing_forks": forcing_forks,
        "seed_cores": 0,
        "recursive_forks": recursive_forks,
        "structural_only": structural_only,
        "recursive_calls": 0,
        "recursive_hits": 0,
        "recursive_limits": 0,
        "window": None if window is None else list(window),
    }

    def learn(core):
        if window is not None:
            kinds = [kind for kind in sorted({kind for kind, _ in problem.pool})
                     if all((kind, t) in problem.variables for t in core["targets"])]
            if not kinds:
                return
            core = {**core, "kind": kinds[0], "kinds": kinds}
        for kind in core.get("kinds", [core["kind"]]):
            problem.exclude(kind, core["targets"])
        result["cores"].append(core)

    if seed_result is not None:
        try:
            same_tiling = type(tiling).from_dict(seed_result["tiling"]) == tiling
        except (TypeError, ValueError):
            same_tiling = False
        if seed_result["k"] != k or not same_tiling:
            raise ValueError("seed template mismatch")
        if window is None and seed_result.get("window") is not None:
            raise ValueError("window seeds require a window search")
        for core in seed_result["cores"]:
            count = replay_search_certificate(
                tiling.size, core["targets"], core["attack"], defender=False
            )
            if count != core["checked_states"]:
                raise ValueError("seed attack replay count mismatch")
            learn(core)
        result["seed_cores"] = len(result["cores"])
    if any(not line for line in problem.lines):
        return {**result, "status": "excluded_singleton_line"}

    def solve(targets, *, minimizing=False):
        if deadline is not None and monotonic() >= deadline:
            raise TemplateLimit("template time budget exhausted")
        kwargs = {} if deadline is None else {"deadline": deadline}
        budget = max_states
        if minimizing and minimize_states is not None:
            budget = min(budget, minimize_states)
        game = game_factory(tiling.size, targets, budget, **kwargs)
        result["local_calls"] += 1
        result["minimize_calls"] += minimizing
        try:
            value = game.safe()
        finally:
            result["local_states"] += game.visited
        return value, game

    selection = {}
    try:
        for iteration in range(max_rounds + 1):
            if deadline is not None and monotonic() >= deadline:
                raise TemplateLimit("template time budget exhausted")
            verdict = problem.solver.check()
            if verdict == z3.unsat:
                return {
                    **result,
                    "status": "excluded_local_games"
                    if result["cores"]
                    else "excluded_pair_constraints",
                }
            if verdict != z3.sat:
                return {
                    **result,
                    "status": "unknown_smt",
                    "reason": problem.solver.reason_unknown(),
                }
            if iteration == max_rounds:
                return {
                    **result,
                    "status": "unknown_round_budget",
                    "unresolved_selection": problem.selection(),
                }
            result["rounds"] += 1
            selection = problem.selection()
            if recursive_forks:
                from connectplay.block_recursive import compile_attack, find_proof, proof_targets

                for kind, targets in sorted(selection.items()):
                    result["recursive_calls"] += 1
                    try:
                        proof = find_proof(targets, max_nodes=min(max_states, 50_000),
                                           deadline=deadline)
                        if proof is None:
                            continue
                        core = proof_targets(proof)
                        rows = compile_attack(
                            tiling.size, proof, max_states=min(max_states, 200_000),
                            deadline=deadline,
                        )
                    except TemplateLimit:
                        raise
                    except SearchLimit:
                        result["recursive_limits"] += 1
                        continue
                    count = replay_search_certificate(
                        tiling.size, core, rows, defender=False
                    )
                    learn({"kind": kind, "targets": core, "attack": rows,
                           "checked_states": count, "source": "recursive", "proof": proof})
                    result["recursive_hits"] += 1
                    break
                else:
                    if structural_only:
                        return {**result, "status": "unknown_structural_filter",
                                "unresolved_selection": selection}
                    kind = None
                if kind is not None:
                    continue
            if window is not None and not selection:
                return {**result, "status": "unknown_window", "unresolved_selection": {}}
            defenses = []
            for kind, targets in sorted(selection.items()):
                safe, game = solve(targets)
                if safe:
                    defenses.append((kind, game))
                    continue
                core = list(game.targets)
                for target in core.copy():
                    smaller = [t for t in core if t != target]
                    try:
                        small_safe, small_game = solve(smaller, minimizing=True)
                    except TemplateLimit:
                        raise
                    except SearchLimit:
                        result["minimize_limits"] += 1
                        continue
                    if not small_safe:
                        core, game = smaller, small_game
                rows = game.certificate(defender=False)
                count = replay_search_certificate(tiling.size, core, rows, defender=False)
                learn(
                    {"kind": kind, "targets": core, "attack": rows, "checked_states": count}
                )
                break
            else:
                if window is not None:
                    return {**result, "status": "unknown_window",
                            "unresolved_selection": selection}
                certificates = []
                for kind, game in defenses:
                    rows = game.certificate(defender=True)
                    count = replay_search_certificate(
                        tiling.size, list(game.targets), rows, defender=True
                    )
                    certificates.append(
                        {
                            "kind": kind,
                            "targets": list(game.targets),
                            "defense": rows,
                            "checked_states": count,
                        }
                    )
                return {**result, "status": "candidate", "certificates": certificates}
    except SearchLimit as error:
        return {
            **result,
            "status": "unknown_template_time"
            if isinstance(error, TemplateLimit)
            else "unknown_local_budget",
            "unresolved_selection": selection,
            "limit_reason": str(error),
        }
    raise AssertionError("unreachable")


def verify_result(result: dict) -> None:
    tiling = BandTiling.from_dict(result["tiling"])
    problem = CoverProblem(
        tiling,
        result["k"],
        timeout_ms=30_000,
        triple_forks=result.get("triple_forks", False),
        centered_forks=result.get("centered_forks", False),
        forcing_forks=result.get("forcing_forks", False),
        window=result.get("window"),
    )
    if (
        len(problem.lines) != result["line_classes"]
        or len(problem.pool) != result["target_variables"]
    ):
        raise ValueError("geometry counts mismatch")
    for core in result["cores"]:
        count = replay_search_certificate(
            tiling.size, core["targets"], core["attack"], defender=False
        )
        if count != core["checked_states"]:
            raise ValueError("attack replay count mismatch")
        kinds = core.get("kinds", [core["kind"]])
        if not kinds or len(set(kinds)) != len(kinds) or core["kind"] not in kinds:
            raise ValueError("invalid attack block types")
        for kind in kinds:
            problem.exclude(kind, core["targets"])
    status = result["status"]
    if status.startswith("excluded_"):
        if problem.solver.check() != z3.unsat:
            raise ValueError("exclusion constraints are not unsatisfiable")
    elif status == "candidate":
        if result.get("window") is not None:
            raise ValueError("a finite window cannot certify an infinite defense")
        selected = {}
        for cert in result["certificates"]:
            if cert["kind"] in selected:
                raise ValueError("duplicate block type")
            replay_search_certificate(
                tiling.size, cert["targets"], cert["defense"], defender=True
            )
            selected[cert["kind"]] = cert["targets"]
        if not all(
            any(t & m == t for kind, m in line for t in selected.get(kind, ()))
            for line in problem.lines
        ):
            raise ValueError("candidate does not cover every line")
    elif not status.startswith("unknown_"):
        raise ValueError("unknown result status")
