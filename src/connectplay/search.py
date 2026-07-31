"""Self-contained PUCT search with deterministic root-parallel merging."""

from __future__ import annotations

import math
import multiprocessing
import queue
import random
import time
from collections.abc import Iterator
from concurrent.futures import ProcessPoolExecutor
from dataclasses import dataclass, field

from connectplay.analysis import analyze
from connectplay.game import Player, Point, Position

SEARCH_SOURCE = "mcts-root-parallel-v1"


@dataclass(frozen=True, slots=True)
class SearchConfig:
    simulations: int = 512
    seed: int = 0
    c_puct: float = 1.5
    candidate_limit: int = 24

    def __post_init__(self) -> None:
        if (
            isinstance(self.simulations, bool)
            or not isinstance(self.simulations, int)
            or self.simulations < 1
        ):
            raise ValueError("simulations must be a positive integer")
        if isinstance(self.c_puct, bool) or not math.isfinite(self.c_puct) or self.c_puct <= 0:
            raise ValueError("c_puct must be a positive finite number")
        if (
            isinstance(self.candidate_limit, bool)
            or not isinstance(self.candidate_limit, int)
            or self.candidate_limit < 1
        ):
            raise ValueError("candidate_limit must be a positive integer")


@dataclass(frozen=True, slots=True)
class SearchCandidate:
    point: Point
    visits: int
    visit_share: float
    value_black: float
    prior: float


@dataclass(frozen=True, slots=True)
class SearchResult:
    source: str
    simulations: int
    workers: int
    elapsed_ms: float
    value_black: float
    candidates: tuple[SearchCandidate, ...]


@dataclass(slots=True)
class _Edge:
    prior: float
    visits: int = 0
    value_sum_black: float = 0.0
    child: _Node | None = None

    @property
    def value_black(self) -> float:
        return self.value_sum_black / self.visits if self.visits else 0.0


@dataclass(slots=True)
class _Node:
    position: Position
    visits: int = 0
    value_sum_black: float = 0.0
    expanded: bool = False
    edges: dict[Point, _Edge] = field(default_factory=dict)

    @property
    def value_black(self) -> float:
        return self.value_sum_black / self.visits if self.visits else 0.0


def _terminal_value(position: Position) -> float:
    if position.winner is Player.BLACK:
        return 1.0
    if position.winner is Player.WHITE:
        return -1.0
    raise ValueError("terminal value requested for a non-terminal position")


def _expand(node: _Node, candidate_limit: int) -> float:
    if node.position.is_terminal:
        node.expanded = True
        return _terminal_value(node.position)

    evaluation = analyze(node.position, limit=candidate_limit)
    node.edges = {
        candidate.point: _Edge(prior=candidate.weight) for candidate in evaluation.candidates
    }
    node.expanded = True
    return evaluation.value_black


def _select_edge(node: _Node, c_puct: float, random_source: random.Random) -> tuple[Point, _Edge]:
    if not node.edges:
        raise ValueError("cannot select an edge from an unexpanded or terminal node")

    perspective = 1.0 if node.position.to_move is Player.BLACK else -1.0
    parent_scale = math.sqrt(max(1, node.visits))
    best_score = -math.inf
    best: list[tuple[Point, _Edge]] = []

    for point, edge in node.edges.items():
        exploitation = perspective * edge.value_black
        exploration = c_puct * edge.prior * parent_scale / (1 + edge.visits)
        score = exploitation + exploration
        if score > best_score + 1e-12:
            best_score = score
            best = [(point, edge)]
        elif abs(score - best_score) <= 1e-12:
            best.append((point, edge))

    return best[random_source.randrange(len(best))]


class SearchTree:
    """Reusable deterministic PUCT tree for incremental analysis."""

    def __init__(self, position: Position, config: SearchConfig) -> None:
        self._config = config
        self._random_source = random.Random(config.seed)
        self._root = _Node(position)
        self._started = time.perf_counter()
        _expand(self._root, config.candidate_limit)

    @property
    def simulations(self) -> int:
        return self._root.visits

    def advance(self, simulations: int) -> None:
        if isinstance(simulations, bool) or not isinstance(simulations, int) or simulations < 1:
            raise ValueError("simulations must be a positive integer")

        for _ in range(simulations):
            node = self._root
            nodes = [self._root]
            edges: list[_Edge] = []

            while node.expanded and node.edges:
                point, edge = _select_edge(node, self._config.c_puct, self._random_source)
                if edge.child is None:
                    edge.child = _Node(node.position.place(point))
                node = edge.child
                edges.append(edge)
                nodes.append(node)
                if node.visits == 0:
                    break

            if node.position.is_terminal:
                value_black = _terminal_value(node.position)
                node.expanded = True
            elif not node.expanded:
                value_black = _expand(node, self._config.candidate_limit)
            else:
                value_black = analyze(
                    node.position, limit=self._config.candidate_limit
                ).value_black

            for visited_node in nodes:
                visited_node.visits += 1
                visited_node.value_sum_black += value_black
            for visited_edge in edges:
                visited_edge.visits += 1
                visited_edge.value_sum_black += value_black

    def result(self, *, workers: int = 1, elapsed_ms: float | None = None) -> SearchResult:
        visited = sum(edge.visits for edge in self._root.edges.values())
        candidates = tuple(
            SearchCandidate(
                point=point,
                visits=edge.visits,
                visit_share=edge.visits / visited if visited else 0.0,
                value_black=edge.value_black,
                prior=edge.prior,
            )
            for point, edge in sorted(
                self._root.edges.items(),
                key=lambda item: (-item[1].visits, item[0][0], item[0][1]),
            )
        )
        return SearchResult(
            source=SEARCH_SOURCE,
            simulations=self.simulations,
            workers=workers,
            elapsed_ms=(
                elapsed_ms
                if elapsed_ms is not None
                else (time.perf_counter() - self._started) * 1000
            ),
            value_black=self._root.value_black,
            candidates=candidates,
        )


def run_search(position: Position, config: SearchConfig) -> SearchResult:
    """Run one deterministic PUCT tree on a finite candidate approximation."""

    tree = SearchTree(position, config)
    tree.advance(config.simulations)
    return tree.result()


def split_simulations(simulations: int, workers: int) -> tuple[int, ...]:
    if isinstance(simulations, bool) or not isinstance(simulations, int) or simulations < 1:
        raise ValueError("simulations must be a positive integer")
    if isinstance(workers, bool) or not isinstance(workers, int) or workers < 1:
        raise ValueError("workers must be a positive integer")
    actual_workers = min(simulations, workers)
    quotient, remainder = divmod(simulations, actual_workers)
    return tuple(quotient + (1 if index < remainder else 0) for index in range(actual_workers))


def merge_search_results(
    results: tuple[SearchResult, ...], elapsed_ms: float | None = None
) -> SearchResult:
    if not results:
        raise ValueError("at least one search result is required")

    total_simulations = sum(result.simulations for result in results)
    root_value = sum(result.value_black * result.simulations for result in results)
    merged: dict[Point, list[float]] = {}
    for result in results:
        for candidate in result.candidates:
            aggregate = merged.setdefault(candidate.point, [0.0, 0.0, 0.0])
            aggregate[0] += candidate.visits
            aggregate[1] += candidate.value_black * candidate.visits
            aggregate[2] += candidate.prior

    total_root_visits = sum(values[0] for values in merged.values())
    worker_count = len(results)
    candidates = tuple(
        SearchCandidate(
            point=point,
            visits=int(values[0]),
            visit_share=values[0] / total_root_visits if total_root_visits else 0.0,
            value_black=values[1] / values[0] if values[0] else 0.0,
            prior=values[2] / worker_count,
        )
        for point, values in sorted(
            merged.items(), key=lambda item: (-item[1][0], item[0][0], item[0][1])
        )
    )
    return SearchResult(
        source=SEARCH_SOURCE,
        simulations=total_simulations,
        workers=worker_count,
        elapsed_ms=(
            elapsed_ms
            if elapsed_ms is not None
            else max(result.elapsed_ms for result in results)
        ),
        value_black=root_value / total_simulations,
        candidates=candidates,
    )


def run_root_parallel_search(
    position: Position,
    config: SearchConfig,
    workers: int,
    executor: ProcessPoolExecutor | None = None,
) -> SearchResult:
    """Run independent root trees in processes, then merge their statistics."""

    shards = split_simulations(config.simulations, workers)
    if len(shards) == 1:
        return run_search(position, config)

    started = time.perf_counter()
    shard_configs = tuple(
        SearchConfig(
            simulations=count,
            seed=config.seed + index * 1_000_003,
            c_puct=config.c_puct,
            candidate_limit=config.candidate_limit,
        )
        for index, count in enumerate(shards)
    )
    owns_executor = executor is None
    if executor is None:
        context = multiprocessing.get_context("spawn")
        executor = ProcessPoolExecutor(max_workers=len(shards), mp_context=context)
    try:
        futures = [executor.submit(run_search, position, shard) for shard in shard_configs]
        results = tuple(future.result() for future in futures)
    finally:
        if owns_executor:
            executor.shutdown(wait=True, cancel_futures=True)
    elapsed_ms = (time.perf_counter() - started) * 1000
    return merge_search_results(results, elapsed_ms=elapsed_ms)


def _stream_search_worker(
    position: Position,
    config: SearchConfig,
    initial_batch: int,
    maximum_batch: int,
    output: object,
) -> None:
    try:
        tree = SearchTree(position, config)
        batch = initial_batch
        while tree.simulations < config.simulations:
            tree.advance(min(batch, config.simulations - tree.simulations))
            complete = tree.simulations == config.simulations
            output.put((tree.result(), complete, None))  # type: ignore[attr-defined]
            batch = min(maximum_batch, batch * 2)
    except Exception as error:
        output.put((None, True, repr(error)))  # type: ignore[attr-defined]


def iter_root_parallel_search(
    position: Position,
    *,
    workers: int,
    max_simulations: int,
    initial_batch: int = 64,
    maximum_batch: int = 1024,
    seed: int = 0,
    c_puct: float = 1.5,
    candidate_limit: int = 24,
) -> Iterator[SearchResult]:
    """Yield cumulative root-parallel snapshots while retaining every worker tree."""

    shards = split_simulations(max_simulations, workers)
    if initial_batch < 1 or maximum_batch < initial_batch:
        raise ValueError("batch sizes must be positive and non-decreasing")

    context = multiprocessing.get_context("spawn")
    outputs = [context.Queue(maxsize=1) for _ in shards]
    processes = []
    started = time.perf_counter()

    try:
        for index, (shard, output) in enumerate(zip(shards, outputs, strict=True)):
            config = SearchConfig(
                simulations=shard,
                seed=seed + index * 1_000_003,
                c_puct=c_puct,
                candidate_limit=candidate_limit,
            )
            process = context.Process(
                target=_stream_search_worker,
                args=(position, config, initial_batch, maximum_batch, output),
                daemon=True,
            )
            process.start()
            processes.append(process)

        complete = [False] * len(processes)
        while not all(complete):
            snapshots = []
            for index, (output, process) in enumerate(
                zip(outputs, processes, strict=True)
            ):
                while True:
                    try:
                        result, complete[index], error = output.get(timeout=0.1)
                        break
                    except queue.Empty:
                        if not process.is_alive():
                            raise RuntimeError(
                                f"search worker {index} stopped before producing a snapshot"
                            ) from None
                if error is not None:
                    raise RuntimeError(f"search worker {index} failed: {error}")
                snapshots.append(result)

            elapsed_ms = (time.perf_counter() - started) * 1000
            yield merge_search_results(tuple(snapshots), elapsed_ms=elapsed_ms)
    finally:
        for process in processes:
            process.join(timeout=0.5)
            if process.is_alive():
                process.terminate()
                process.join(timeout=0.5)
        for output in outputs:
            output.close()
            output.join_thread()
