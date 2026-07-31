from __future__ import annotations

import unittest

from connectplay.game import Position, Rules
from connectplay.search import (
    SearchConfig,
    SearchTree,
    iter_root_parallel_search,
    merge_search_results,
    run_root_parallel_search,
    run_search,
    split_simulations,
)


class SearchTests(unittest.TestCase):
    def test_configuration_rejects_invalid_values(self) -> None:
        for simulations in (0, -1, True, 1.5):
            with self.subTest(simulations=simulations), self.assertRaises(ValueError):
                SearchConfig(simulations=simulations)  # type: ignore[arg-type]

    def test_empty_position_has_only_canonical_origin(self) -> None:
        result = run_search(Position.empty(Rules(5)), SearchConfig(simulations=32, seed=4))
        self.assertEqual(result.simulations, 32)
        self.assertEqual(len(result.candidates), 1)
        self.assertEqual(result.candidates[0].point, (0, 0))
        self.assertEqual(result.candidates[0].visits, 32)
        self.assertEqual(result.candidates[0].visit_share, 1.0)

    def test_same_seed_is_reproducible(self) -> None:
        position = Position.from_moves(Rules(4), [(0, 0), (1, 1), (0, 1)])
        config = SearchConfig(simulations=96, seed=23)
        first = run_search(position, config)
        second = run_search(position, config)
        self.assertEqual(first.value_black, second.value_black)
        self.assertEqual(first.candidates, second.candidates)

    def test_incremental_tree_matches_single_fixed_budget(self) -> None:
        position = Position.from_moves(Rules(4), [(0, 0), (1, 1), (0, 1)])
        config = SearchConfig(simulations=96, seed=23)
        tree = SearchTree(position, config)
        tree.advance(32)
        first_snapshot = tree.result()
        tree.advance(64)

        self.assertEqual(first_snapshot.simulations, 32)
        self.assertEqual(tree.result().value_black, run_search(position, config).value_black)
        self.assertEqual(tree.result().candidates, run_search(position, config).candidates)

    def test_black_immediate_win_is_ranked_first(self) -> None:
        moves = [(0, 0), (20, 20), (1, 0), (20, 21), (2, 0), (20, 22)]
        position = Position.from_moves(Rules(4), moves)
        result = run_search(position, SearchConfig(simulations=192, seed=7))
        self.assertIn(result.candidates[0].point, {(-1, 0), (3, 0)})
        self.assertGreater(result.candidates[0].value_black, 0.99)

    def test_white_immediate_win_uses_black_value_sign(self) -> None:
        moves = [
            (20, 20),
            (0, 0),
            (20, 21),
            (1, 0),
            (21, 20),
            (2, 0),
            (21, 21),
        ]
        position = Position.from_moves(Rules(4), moves)
        result = run_search(position, SearchConfig(simulations=192, seed=8))
        self.assertIn(result.candidates[0].point, {(-1, 0), (3, 0)})
        self.assertLess(result.candidates[0].value_black, -0.99)

    def test_mandatory_block_is_preferred(self) -> None:
        moves = [(20, 20), (0, 0), (20, 21), (1, 0), (21, 20), (2, 0)]
        position = Position.from_moves(Rules(4), moves)
        result = run_search(position, SearchConfig(simulations=256, seed=9))
        self.assertIn(result.candidates[0].point, {(-1, 0), (3, 0)})

    def test_terminal_value_is_exact(self) -> None:
        moves = [(0, 0), (10, 10), (1, 0), (11, 10), (2, 0)]
        position = Position.from_moves(Rules(3), moves)
        result = run_search(position, SearchConfig(simulations=8))
        self.assertEqual(result.value_black, 1.0)
        self.assertEqual(result.candidates, ())

    def test_simulation_split_is_exact(self) -> None:
        self.assertEqual(split_simulations(10, 3), (4, 3, 3))
        self.assertEqual(split_simulations(2, 8), (1, 1))
        self.assertEqual(sum(split_simulations(1024, 4)), 1024)
        for workers in (0, -1, True, 1.5):
            with self.subTest(workers=workers), self.assertRaises(ValueError):
                split_simulations(32, workers)  # type: ignore[arg-type]

    def test_merge_preserves_total_visits(self) -> None:
        position = Position.from_moves(Rules(4), [(0, 0), (1, 1)])
        first = run_search(position, SearchConfig(simulations=32, seed=1))
        second = run_search(position, SearchConfig(simulations=33, seed=2))
        merged = merge_search_results((first, second), elapsed_ms=12.5)
        self.assertEqual(merged.simulations, 65)
        self.assertEqual(merged.workers, 2)
        self.assertEqual(sum(candidate.visits for candidate in merged.candidates), 65)
        self.assertAlmostEqual(sum(candidate.visit_share for candidate in merged.candidates), 1.0)

    def test_two_process_root_search_is_reproducible(self) -> None:
        position = Position.from_moves(Rules(4), [(0, 0), (1, 1), (0, 1)])
        config = SearchConfig(simulations=64, seed=101)
        first = run_root_parallel_search(position, config, workers=2)
        second = run_root_parallel_search(position, config, workers=2)
        self.assertEqual(first.simulations, 64)
        self.assertEqual(first.workers, 2)
        self.assertEqual(first.value_black, second.value_black)
        self.assertEqual(first.candidates, second.candidates)

    def test_parallel_snapshots_are_monotonic_and_reach_limit(self) -> None:
        position = Position.from_moves(Rules(4), [(0, 0), (1, 1), (0, 1)])
        snapshots = tuple(
            iter_root_parallel_search(
                position,
                workers=2,
                max_simulations=192,
                initial_batch=16,
                maximum_batch=32,
                seed=31,
            )
        )

        counts = [snapshot.simulations for snapshot in snapshots]
        self.assertGreater(len(counts), 1)
        self.assertEqual(counts, sorted(set(counts)))
        self.assertEqual(counts[-1], 192)
        self.assertTrue(all(snapshot.workers == 2 for snapshot in snapshots))
        self.assertTrue(
            all(
                sum(candidate.visits for candidate in snapshot.candidates)
                == snapshot.simulations
                for snapshot in snapshots
            )
        )


if __name__ == "__main__":
    unittest.main()
