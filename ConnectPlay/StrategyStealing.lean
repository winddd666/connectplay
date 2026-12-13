import ConnectPlay.Strategy

namespace ConnectPlay

private theorem freshPoint (s : GameState) : ∃ p, s.IsLegalMove p := by
  suffices ∀ xs : List Point, ∃ n : Int, ∀ p ∈ xs, p.x < n by
    obtain ⟨n, bound⟩ := this s.occupied
    exact ⟨⟨n, 0⟩, fun h => (Int.lt_irrefl n) (bound _ h)⟩
  intro xs
  induction xs with
  | nil => exact ⟨0, by simp⟩
  | cons x xs ih =>
    obtain ⟨n, bound⟩ := ih
    refine ⟨max n (x.x + 1), ?_⟩
    intro p hp
    rcases List.mem_cons.mp hp with rfl | h
    · omega
    · have := bound p h
      omega

private theorem transferWin {k : Nat} {a b : GameState} (sub : a.white ⊆ b.black)
    (win : a.HasWinner k .white) : b.HasWinner k .black := by
  obtain ⟨x, d, line⟩ := win
  exact ⟨x, d, fun i hi => sub (line i hi)⟩

-- Copy a white move as black on the other board. If already covered, play anywhere.
private theorem copyMove {a b : GameState} (ta : a.toMove = .white)
    (tb : b.toMove = .black) (ab : a.white ⊆ b.black) (ba : b.white ⊆ a.black)
    {p : Point} (legal : a.IsLegalMove p) :
    ∃ q, b.IsLegalMove q ∧ (a.play p).white ⊆ (b.play q).black ∧
      (b.play q).white ⊆ (a.play p).black := by
  have covered : ∃ q, b.IsLegalMove q ∧ p ∈ q :: b.black := by
    by_cases h : p ∈ b.black
    · obtain ⟨q, hq⟩ := freshPoint b
      exact ⟨q, hq, List.mem_cons_of_mem _ h⟩
    · refine ⟨p, ?_, by simp⟩
      intro hp
      rcases List.mem_append.mp hp with left | right
      · exact h left
      · exact legal (List.mem_append.mpr (.inl (ba right)))
  obtain ⟨q, hq, mem⟩ := covered
  refine ⟨q, hq, ?_⟩
  simp only [GameState.play, ta, tb]
  exact ⟨List.cons_subset.mpr ⟨mem, fun _ h => List.mem_cons_of_mem _ (ab h)⟩, ba⟩

-- The two copies have opposite turns. At least one white side has not won.
private theorem incompatible {k : Nat} {a : GameState} (wa : WinningStrategy k .white a)
    {b : GameState} (wb : WinningStrategy k .white b)
    (turn : b.toMove = a.toMove.other) (ab : a.white ⊆ b.black) (ba : b.white ⊆ a.black)
    (live : ¬ a.HasWinner k .white ∨ ¬ b.HasWinner k .white) : False := by
  induction wa generalizing b with
  | won win =>
    cases wb with
    | won other => exact live.elim (· win) (· other)
    | move _ no _ _ _ | await _ no _ => exact no (transferWin ab win)
  | @move a ta no p legal _ ih =>
    cases wb with
    | won win => exact no (transferWin ba win)
    | move tb _ _ _ _ => simp [ta, tb] at turn
    | await tb _ next =>
      obtain ⟨q, hq, sub, rev⟩ := copyMove ta tb ab ba legal
      apply ih (next q hq) _ sub rev
      · right
        simpa only [GameState.HasWinner, GameState.stones, GameState.play, tb,
          Player.other] using (show ¬ b.HasWinner k .white from fun h => no (transferWin ba h))
      · simp [GameState.play, ta, tb]
  | @await a ta no _ ih =>
    cases wb with
    | won win => exact no (transferWin ba win)
    | await tb _ _ => simp [ta, tb] at turn
    | move tb nb p legal next =>
      obtain ⟨q, hq, sub, rev⟩ := copyMove tb ta ba ab legal
      apply ih q hq next _ rev sub
      · left
        simpa only [GameState.HasWinner, GameState.stones, GameState.play, ta,
          Player.other] using (show ¬ a.HasWinner k .white from fun h => nb (transferWin ab h))
      · simp [GameState.play, ta, tb]

theorem not_secondWin (k : Nat) : ¬ SecondWin (k + 1) := by
  intro w
  have empty : ¬ GameState.initial.HasWinner (k + 1) .white := not_hasWin_empty k
  cases (show WinningStrategy (k + 1) .white .initial from w) with
  | won win => exact empty win
  | move turn _ _ _ _ => cases turn
  | await _ _ next =>
    exact incompatible (next ⟨0,0⟩ (by simp [GameState.IsLegalMove, GameState.occupied,
      GameState.initial])) w rfl (by simp [GameState.play, GameState.initial])
      (by simp [GameState.initial]) (.inr empty)

end ConnectPlay
