import ConnectPlay.Rules

namespace ConnectPlay

/--
A finite, well-founded winning strategy tree.

At the target player's nodes the tree supplies one legal move. At the opponent's
nodes it supplies a continuation for every legal point on the infinite board.
The `opponentHasNotWon` premises enforce the immediate-stop rule. Since stones
are never removed, continuing below an already won target position cannot create
a false winning certificate; the canonical constructor there is `won`.
-/
inductive WinningStrategy (k : Nat) (target : Player) : GameState -> Prop where
  | won {state} :
      state.HasWinner k target ->
      WinningStrategy k target state
  | move {state} :
      state.toMove = target ->
      ¬ state.HasWinner k target.other ->
      (point : Point) ->
      state.IsLegalMove point ->
      WinningStrategy k target (state.play point) ->
      WinningStrategy k target state
  | await {state} :
      state.toMove = target.other ->
      ¬ state.HasWinner k target.other ->
      ((point : Point) -> state.IsLegalMove point ->
        WinningStrategy k target (state.play point)) ->
      WinningStrategy k target state

/-- Black has a finite forced win from the empty `rules-v1` board. -/
def FirstWin (k : Nat) : Prop := WinningStrategy k .black .initial

/-- White has a finite forced win from the empty `rules-v1` board. -/
def SecondWin (k : Nat) : Prop := WinningStrategy k .white .initial

end ConnectPlay
