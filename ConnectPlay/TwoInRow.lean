import ConnectPlay.Strategy

namespace ConnectPlay

namespace TwoInRow

def origin : Point := { x := 0, y := 0 }
def east : Point := { x := 1, y := 0 }
def west : Point := { x := -1, y := 0 }

/-- If White occupies the east neighbor, use west; otherwise use east. -/
def reply (whiteMove : Point) : Point :=
  if whiteMove = east then west else east

@[simp] theorem east_ne_origin : east ≠ origin := by decide
@[simp] theorem west_ne_origin : west ≠ origin := by decide
@[simp] theorem west_ne_east : west ≠ east := by decide

theorem reply_is_legal (whiteMove : Point) (whiteMoveLegal : whiteMove ≠ origin) :
    reply whiteMove ≠ origin ∧ reply whiteMove ≠ whiteMove := by
  by_cases eastTaken : whiteMove = east
  · subst whiteMove
    simp [reply]
  · constructor
    · simp [reply, eastTaken]
    · have eastNeWhite : east ≠ whiteMove := fun equal => eastTaken equal.symm
      simpa only [reply, if_neg eastTaken] using eastNeWhite

theorem east_pair_is_line : HasWin 2 [east, origin] := by
  refine ⟨origin, .horizontal, ?_⟩
  intro i hi
  have cases : i = 0 ∨ i = 1 := by omega
  rcases cases with rfl | rfl <;>
    simp [linePoint, Direction.dx, Direction.dy, east, origin]

theorem west_pair_is_line : HasWin 2 [west, origin] := by
  refine ⟨west, .horizontal, ?_⟩
  intro i hi
  have cases : i = 0 ∨ i = 1 := by omega
  rcases cases with rfl | rfl <;>
    simp [linePoint, Direction.dx, Direction.dy, west, origin]

theorem reply_completes_black_line (whiteMove : Point) :
    HasWin 2 [reply whiteMove, origin] := by
  by_cases eastTaken : whiteMove = east
  · simpa [reply, eastTaken] using west_pair_is_line
  · simpa [reply, eastTaken] using east_pair_is_line

/--
Black plays the origin. After White's arbitrary legal reply, at least one
horizontal neighbor remains empty, so Black takes it and completes a 2-line.
-/
theorem firstWin : FirstWin 2 := by
  refine WinningStrategy.move (state := .initial) rfl ?_ origin ?_ ?_
  · simpa [GameState.HasWinner, GameState.stones, GameState.initial] using
      not_hasWin_empty 1
  · simp [GameState.IsLegalMove, GameState.occupied, GameState.initial, origin]
  · refine WinningStrategy.await rfl ?_ ?_
    · simpa [GameState.HasWinner, GameState.stones, GameState.play, GameState.initial] using
        not_hasWin_empty 1
    · intro whiteMove whiteLegal
      have whiteMoveNeOrigin : whiteMove ≠ origin := by
        simpa [GameState.IsLegalMove, GameState.occupied, GameState.play,
          GameState.initial] using whiteLegal
      obtain ⟨replyNeOrigin, replyNeWhite⟩ := reply_is_legal whiteMove whiteMoveNeOrigin
      refine WinningStrategy.move rfl ?_ (reply whiteMove) ?_ ?_
      · simpa [GameState.HasWinner, GameState.stones, GameState.play,
          GameState.initial] using not_hasWin_two_singleton whiteMove
      · simp [GameState.IsLegalMove, GameState.occupied, GameState.play,
          GameState.initial, replyNeOrigin, replyNeWhite]
      · apply WinningStrategy.won
        simpa [GameState.HasWinner, GameState.stones, GameState.play,
          GameState.initial] using reply_completes_black_line whiteMove

end TwoInRow

theorem firstWin_two : FirstWin 2 := TwoInRow.firstWin

end ConnectPlay
