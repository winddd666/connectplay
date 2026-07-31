from __future__ import annotations

import unittest

from connectplay.analysis import analyze, candidate_points
from connectplay.game import Position, Rules


class HeuristicAnalysisTests(unittest.TestCase):
    def test_empty_position_has_canonical_origin_candidate(self) -> None:
        position = Position.empty(Rules(5))
        self.assertEqual(candidate_points(position), ((0, 0),))
        result = analyze(position)
        self.assertEqual(result.candidates[0].point, (0, 0))
        self.assertEqual(result.candidates[0].weight, 1.0)

    def test_immediate_win_is_ranked_first(self) -> None:
        moves = [(0, 0), (20, 20), (1, 0), (20, 21), (2, 0), (20, 22)]
        result = analyze(Position.from_moves(Rules(4), moves))
        winning = {
            candidate.point for candidate in result.candidates if "wins_now" in candidate.tags
        }
        self.assertEqual(winning, {(-1, 0), (3, 0)})
        self.assertIn("wins_now", result.candidates[0].tags)
        self.assertEqual(result.value_black, 0.98)

    def test_opponent_win_is_identified_as_mandatory_block(self) -> None:
        moves = [(20, 20), (0, 0), (20, 21), (1, 0), (21, 20), (2, 0)]
        result = analyze(Position.from_moves(Rules(4), moves))
        blocking = {
            candidate.point for candidate in result.candidates if "blocks_win" in candidate.tags
        }
        self.assertEqual(blocking, {(-1, 0), (3, 0)})
        self.assertIn("blocks_win", result.candidates[0].tags)

    def test_terminal_position_has_no_candidates(self) -> None:
        moves = [(0, 0), (10, 10), (1, 0), (11, 10), (2, 0)]
        result = analyze(Position.from_moves(Rules(3), moves))
        self.assertEqual(result.value_black, 1.0)
        self.assertEqual(result.candidates, ())


if __name__ == "__main__":
    unittest.main()
