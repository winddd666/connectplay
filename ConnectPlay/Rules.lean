import Std.Tactic

namespace ConnectPlay

/-- An integer point on the infinite board from `rules-v1`. -/
structure Point where
  x : Int
  y : Int
deriving DecidableEq, Repr

/-- The four representative directions admitted by `rules-v1`. -/
inductive Direction where
  | horizontal
  | vertical
  | diagonalUp
  | diagonalDown
deriving DecidableEq, Repr

namespace Direction

def dx : Direction -> Int
  | .horizontal | .diagonalUp | .diagonalDown => 1
  | .vertical => 0

def dy : Direction -> Int
  | .horizontal => 0
  | .vertical | .diagonalUp => 1
  | .diagonalDown => -1

end Direction

inductive Player where
  | black
  | white
deriving DecidableEq, Repr

namespace Player

@[simp]
def other : Player -> Player
  | .black => .white
  | .white => .black

@[simp] theorem other_other (player : Player) : player.other.other = player := by
  cases player <;> rfl

end Player

/-- The point at offset `i` from `start` in one of the four rule directions. -/
def linePoint (start : Point) (direction : Direction) (i : Nat) : Point :=
  { x := start.x + i * direction.dx, y := start.y + i * direction.dy }

@[simp] theorem linePoint_zero (start : Point) (direction : Direction) :
    linePoint start direction 0 = start := by
  simp [linePoint]

theorem linePoint_one_ne_start (start : Point) (direction : Direction) :
    linePoint start direction 1 ≠ start := by
  cases direction
  · intro equal
    have xEqual := congrArg Point.x equal
    simp [linePoint, Direction.dx, Direction.dy] at xEqual
    omega
  · intro equal
    have yEqual := congrArg Point.y equal
    simp [linePoint, Direction.dx, Direction.dy] at yEqual
    omega
  · intro equal
    have xEqual := congrArg Point.x equal
    simp [linePoint, Direction.dx, Direction.dy] at xEqual
    omega
  · intro equal
    have xEqual := congrArg Point.x equal
    simp [linePoint, Direction.dx, Direction.dy] at xEqual
    omega

theorem linePoint_injective (start : Point) (direction : Direction) :
    Function.Injective (linePoint start direction) := by
  intro i j equal
  cases direction
  · have xEqual := congrArg Point.x equal
    simp [linePoint, Direction.dx, Direction.dy] at xEqual
    omega
  · have yEqual := congrArg Point.y equal
    simp [linePoint, Direction.dx, Direction.dy] at yEqual
    omega
  · have xEqual := congrArg Point.x equal
    simp [linePoint, Direction.dx, Direction.dy] at xEqual
    omega
  · have xEqual := congrArg Point.x equal
    simp [linePoint, Direction.dx, Direction.dy] at xEqual
    omega

/-- A set of stones contains a (possibly embedded in a longer) `k`-line. -/
def HasWin (k : Nat) (stones : List Point) : Prop :=
  exists start direction, forall i, i < k -> linePoint start direction i ∈ stones

theorem not_hasWin_empty (k : Nat) : ¬ HasWin (k + 1) [] := by
  rintro ⟨start, direction, points⟩
  simpa using points 0 (Nat.zero_lt_succ k)

theorem not_hasWin_two_singleton (point : Point) : ¬ HasWin 2 [point] := by
  rintro ⟨start, direction, points⟩
  have atZero := points 0 (by omega)
  have atOne := points 1 (by omega)
  simp only [List.mem_singleton] at atZero atOne
  apply linePoint_one_ne_start start direction
  calc
    linePoint start direction 1 = point := atOne
    _ = linePoint start direction 0 := atZero.symm
    _ = start := linePoint_zero start direction

theorem not_hasWin_three_singleton (point : Point) : ¬ HasWin 3 [point] := by
  intro win
  apply not_hasWin_two_singleton point
  rcases win with ⟨start, direction, points⟩
  exact ⟨start, direction, fun i hi => points i (by omega)⟩

theorem not_hasWin_three_pair (first second : Point) : ¬ HasWin 3 [first, second] := by
  rintro ⟨start, direction, points⟩
  have atZero := points 0 (by omega)
  have atOne := points 1 (by omega)
  have atTwo := points 2 (by omega)
  simp only [List.mem_cons, List.not_mem_nil, or_false] at atZero atOne atTwo
  rcases atZero with zeroFirst | zeroSecond
  · rcases atOne with oneFirst | oneSecond
    · have equal : linePoint start direction 0 = linePoint start direction 1 :=
        zeroFirst.trans oneFirst.symm
      have := linePoint_injective start direction equal
      omega
    · rcases atTwo with twoFirst | twoSecond
      · have equal : linePoint start direction 0 = linePoint start direction 2 :=
          zeroFirst.trans twoFirst.symm
        have := linePoint_injective start direction equal
        omega
      · have equal : linePoint start direction 1 = linePoint start direction 2 :=
          oneSecond.trans twoSecond.symm
        have := linePoint_injective start direction equal
        omega
  · rcases atOne with oneFirst | oneSecond
    · rcases atTwo with twoFirst | twoSecond
      · have equal : linePoint start direction 1 = linePoint start direction 2 :=
          oneFirst.trans twoFirst.symm
        have := linePoint_injective start direction equal
        omega
      · have equal : linePoint start direction 0 = linePoint start direction 2 :=
          zeroSecond.trans twoSecond.symm
        have := linePoint_injective start direction equal
        omega
    · have equal : linePoint start direction 0 = linePoint start direction 1 :=
        zeroSecond.trans oneSecond.symm
      have := linePoint_injective start direction equal
      omega

/-- A finite reachable state. `history` is chronological and retains full-history strategies. -/
structure GameState where
  history : List Point
  black : List Point
  white : List Point
  toMove : Player
deriving Repr

namespace GameState

def initial : GameState :=
  { history := [], black := [], white := [], toMove := .black }

def stones (state : GameState) : Player -> List Point
  | .black => state.black
  | .white => state.white

def occupied (state : GameState) : List Point := state.black ++ state.white

def IsLegalMove (state : GameState) (point : Point) : Prop := point ∉ state.occupied

/-- Apply one legal move. Legality is carried by the strategy tree, not rechecked here. -/
def play (state : GameState) (point : Point) : GameState :=
  match state.toMove with
  | .black =>
      { history := state.history ++ [point]
        black := point :: state.black
        white := state.white
        toMove := .white }
  | .white =>
      { history := state.history ++ [point]
        black := state.black
        white := point :: state.white
        toMove := .black }

def HasWinner (k : Nat) (state : GameState) (player : Player) : Prop :=
  HasWin k (state.stones player)

end GameState

end ConnectPlay
