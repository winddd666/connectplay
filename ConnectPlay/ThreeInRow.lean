import ConnectPlay.Strategy

namespace ConnectPlay

namespace ThreeInRow

def origin : Point := { x := 0, y := 0 }
def east : Point := { x := 1, y := 0 }
def west : Point := { x := -1, y := 0 }
def eastTwo : Point := { x := 2, y := 0 }
def north : Point := { x := 0, y := 1 }
def south : Point := { x := 0, y := -1 }
def northTwo : Point := { x := 0, y := 2 }

def blocksHorizontalSetup (whiteMove : Point) : Prop :=
  whiteMove = west ∨ whiteMove = east ∨ whiteMove = eastTwo

instance (whiteMove : Point) : Decidable (blocksHorizontalSetup whiteMove) :=
  inferInstanceAs (Decidable (whiteMove = west ∨ whiteMove = east ∨ whiteMove = eastTwo))

theorem horizontalWestWin : HasWin 3 [west, east, origin] := by
  refine ⟨west, .horizontal, ?_⟩
  intro i hi
  have cases : i = 0 ∨ i = 1 ∨ i = 2 := by omega
  rcases cases with rfl | rfl | rfl <;>
    simp [linePoint, Direction.dx, Direction.dy, west, east, origin]

theorem horizontalEastWin : HasWin 3 [eastTwo, east, origin] := by
  refine ⟨origin, .horizontal, ?_⟩
  intro i hi
  have cases : i = 0 ∨ i = 1 ∨ i = 2 := by omega
  rcases cases with rfl | rfl | rfl <;>
    simp [linePoint, Direction.dx, Direction.dy, eastTwo, east, origin]

theorem verticalSouthWin : HasWin 3 [south, north, origin] := by
  refine ⟨south, .vertical, ?_⟩
  intro i hi
  have cases : i = 0 ∨ i = 1 ∨ i = 2 := by omega
  rcases cases with rfl | rfl | rfl <;>
    simp [linePoint, Direction.dx, Direction.dy, south, north, origin]

theorem verticalNorthWin : HasWin 3 [northTwo, north, origin] := by
  refine ⟨origin, .vertical, ?_⟩
  intro i hi
  have cases : i = 0 ∨ i = 1 ∨ i = 2 := by omega
  rcases cases with rfl | rfl | rfl <;>
    simp [linePoint, Direction.dx, Direction.dy, northTwo, north, origin]

theorem firstWin : FirstWin 3 := by
  refine WinningStrategy.move (state := .initial) rfl ?_ origin ?_ ?_
  · simpa [GameState.HasWinner, GameState.stones, GameState.initial] using
      not_hasWin_empty 2
  · simp [GameState.IsLegalMove, GameState.occupied, GameState.initial, origin]
  · refine WinningStrategy.await rfl ?_ ?_
    · simpa [GameState.HasWinner, GameState.stones, GameState.play, GameState.initial] using
        not_hasWin_empty 2
    · intro whiteOne whiteOneLegal
      have whiteOneNeOrigin : whiteOne ≠ origin := by
        simpa [GameState.IsLegalMove, GameState.occupied, GameState.play,
          GameState.initial] using whiteOneLegal
      by_cases blocked : blocksHorizontalSetup whiteOne
      · have whiteOneHorizontal : whiteOne = west ∨ whiteOne = east ∨ whiteOne = eastTwo :=
          blocked
        refine WinningStrategy.move rfl ?_ north ?_ ?_
        · simpa [GameState.HasWinner, GameState.stones, GameState.play,
            GameState.initial] using not_hasWin_three_singleton whiteOne
        · rcases whiteOneHorizontal with rfl | rfl | rfl <;>
            simp [GameState.IsLegalMove, GameState.occupied, GameState.play,
              GameState.initial, north, origin, west, east, eastTwo]
        · refine WinningStrategy.await rfl ?_ ?_
          · simpa [GameState.HasWinner, GameState.stones, GameState.play,
              GameState.initial] using not_hasWin_three_singleton whiteOne
          · intro whiteTwo whiteTwoLegal
            by_cases southTaken : whiteTwo = south
            · subst whiteTwo
              refine WinningStrategy.move rfl ?_ northTwo ?_ ?_
              · simpa [GameState.HasWinner, GameState.stones, GameState.play,
                  GameState.initial] using not_hasWin_three_pair south whiteOne
              · rcases whiteOneHorizontal with rfl | rfl | rfl <;>
                  simp [GameState.IsLegalMove, GameState.occupied, GameState.play,
                    GameState.initial, northTwo, north, south, origin, west, east, eastTwo]
              · apply WinningStrategy.won
                simpa [GameState.HasWinner, GameState.stones, GameState.play,
                  GameState.initial] using verticalNorthWin
            · refine WinningStrategy.move rfl ?_ south ?_ ?_
              · simpa [GameState.HasWinner, GameState.stones, GameState.play,
                  GameState.initial] using not_hasWin_three_pair whiteTwo whiteOne
              · have southNeWhiteTwo : south ≠ whiteTwo := fun equal => southTaken equal.symm
                have southPointNeWhiteTwo : ({ x := 0, y := -1 } : Point) ≠ whiteTwo := by
                  simpa [south] using southNeWhiteTwo
                rcases whiteOneHorizontal with rfl | rfl | rfl <;>
                  simp [GameState.IsLegalMove, GameState.occupied, GameState.play,
                    GameState.initial, southPointNeWhiteTwo, south, north, origin, west, east,
                    eastTwo]
              · apply WinningStrategy.won
                simpa [GameState.HasWinner, GameState.stones, GameState.play,
                  GameState.initial] using verticalSouthWin
      · have whiteOneNeWest : whiteOne ≠ west := fun equal => blocked (Or.inl equal)
        have whiteOneNeEast : whiteOne ≠ east := fun equal => blocked (Or.inr (Or.inl equal))
        have whiteOneNeEastTwo : whiteOne ≠ eastTwo :=
          fun equal => blocked (Or.inr (Or.inr equal))
        have eastNeWhiteOne : east ≠ whiteOne := fun equal => whiteOneNeEast equal.symm
        have eastPointNeWhiteOne : ({ x := 1, y := 0 } : Point) ≠ whiteOne := by
          simpa [east] using eastNeWhiteOne
        refine WinningStrategy.move rfl ?_ east ?_ ?_
        · simpa [GameState.HasWinner, GameState.stones, GameState.play,
            GameState.initial] using not_hasWin_three_singleton whiteOne
        · simp [GameState.IsLegalMove, GameState.occupied, GameState.play,
            GameState.initial, eastPointNeWhiteOne, east, origin]
        · refine WinningStrategy.await rfl ?_ ?_
          · simpa [GameState.HasWinner, GameState.stones, GameState.play,
              GameState.initial] using not_hasWin_three_singleton whiteOne
          · intro whiteTwo whiteTwoLegal
            by_cases westTaken : whiteTwo = west
            · subst whiteTwo
              have eastTwoNeWhiteOne : eastTwo ≠ whiteOne :=
                fun equal => whiteOneNeEastTwo equal.symm
              have eastTwoPointNeWhiteOne : ({ x := 2, y := 0 } : Point) ≠ whiteOne := by
                simpa [eastTwo] using eastTwoNeWhiteOne
              refine WinningStrategy.move rfl ?_ eastTwo ?_ ?_
              · simpa [GameState.HasWinner, GameState.stones, GameState.play,
                  GameState.initial] using not_hasWin_three_pair west whiteOne
              · simp [GameState.IsLegalMove, GameState.occupied, GameState.play,
                  GameState.initial, eastTwoPointNeWhiteOne, eastTwo, east, west, origin]
              · apply WinningStrategy.won
                simpa [GameState.HasWinner, GameState.stones, GameState.play,
                  GameState.initial] using horizontalEastWin
            · refine WinningStrategy.move rfl ?_ west ?_ ?_
              · simpa [GameState.HasWinner, GameState.stones, GameState.play,
                  GameState.initial] using not_hasWin_three_pair whiteTwo whiteOne
              · have westNeWhiteTwo : west ≠ whiteTwo := fun equal => westTaken equal.symm
                have westNeWhiteOne : west ≠ whiteOne :=
                  fun equal => whiteOneNeWest equal.symm
                have westPointNeWhiteTwo : ({ x := -1, y := 0 } : Point) ≠ whiteTwo := by
                  simpa [west] using westNeWhiteTwo
                have westPointNeWhiteOne : ({ x := -1, y := 0 } : Point) ≠ whiteOne := by
                  simpa [west] using westNeWhiteOne
                simp [GameState.IsLegalMove, GameState.occupied, GameState.play,
                  GameState.initial, westPointNeWhiteOne, westPointNeWhiteTwo, west, east,
                  origin]
              · apply WinningStrategy.won
                simpa [GameState.HasWinner, GameState.stones, GameState.play,
                  GameState.initial] using horizontalWestWin

end ThreeInRow

theorem firstWin_three : FirstWin 3 := ThreeInRow.firstWin

end ConnectPlay
