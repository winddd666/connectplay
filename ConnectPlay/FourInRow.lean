import ConnectPlay.FourCertificate
import ConnectPlay.FourInRowSoundness

namespace ConnectPlay.FourInRow

open FourCertificate FourInRowGeometry FourInRowModel FourInRowSoundness

theorem all_white_states_covered :
    parsed.whiteStates.all (whiteCovered choices whiteSet) = true := by
  have checked := checks
  simp only [checkClosureParsed, Bool.and_eq_true] at checked
  simpa [choices, whiteSet] using checked.2.2.2

def certificateInitial : ModelState :=
  { black := insert 0 (index 5 5)
    white := 0
    outside := 0 }

theorem initial_model_member : whiteSet.contains certificateInitial = true := by
  have checked := checks
  simp only [checkClosureParsed, Bool.and_eq_true] at checked
  simpa [whiteSet, certificateInitial] using checked.2.2.1

theorem white_covered_of_member {state : ModelState}
    (member : whiteSet.contains state = true) :
    whiteCovered choices whiteSet state = true := by
  have listMember : state ∈ parsed.whiteStates := by
    have contained : parsed.whiteStates.contains state = true := by
      simpa only [whiteSet, Std.HashMap.contains_unitOfList] using member
    exact List.contains_iff_mem.mp contained
  exact List.all_eq_true.mp all_white_states_covered state listMember

def origin : Point := { x := 0, y := 0 }

theorem origin_is_decoded : decode (index 5 5) = origin := by
  decide

theorem initial_after_opening_model :
    modelOf (GameState.initial.play origin) = certificateInitial := by
  have pointBound : index 5 5 < boardSize := by decide
  have afterEq := modelOf_play_black (state := GameState.initial) rfl pointBound
  rw [origin_is_decoded] at afterEq
  simpa [certificateInitial, GameState.initial, modelOf, encodeStones, outsideCount]
    using afterEq

theorem firstWin : FirstWin 4 := by
  refine WinningStrategy.move (state := GameState.initial) rfl ?_ origin ?_ ?_
  · simpa [GameState.HasWinner, GameState.stones, GameState.initial] using
      not_hasWin_empty 3
  · simp [GameState.IsLegalMove, GameState.occupied, GameState.initial]
  · apply winningStrategy_of_member white_covered_of_member
    · simp [GameState.play, GameState.initial]
    · rw [initial_after_opening_model]
      exact initial_model_member

end ConnectPlay.FourInRow

namespace ConnectPlay

theorem firstWin_four : FirstWin 4 := FourInRow.firstWin

end ConnectPlay
