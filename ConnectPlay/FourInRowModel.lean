import ConnectPlay.Rules

namespace ConnectPlay.FourInRowModel

def width : Nat := 12
def height : Nat := 11
def boardSize : Nat := width * height
def target : Nat := 4
def coreMinX : Nat := 3
def coreMaxX : Nat := 9
def coreMinY : Nat := 3
def coreMaxY : Nat := 8

def index (x y : Nat) : Nat := y * width + x
def bit (point : Nat) : Nat := 2 ^ point
def contains (stones point : Nat) : Bool := Nat.testBit stones point
def insert (stones point : Nat) : Nat := Nat.lor stones (bit point)
def occupied (black white : Nat) : Nat := Nat.lor black white

def isCore (point : Nat) : Bool :=
  let x := point % width
  let y := point / width
  coreMinX <= x && x < coreMaxX && coreMinY <= y && y < coreMaxY

structure Line where
  points : List Nat
  mask : Nat
deriving Repr

def makeLine (points : List Nat) : Line :=
  { points, mask := points.foldl insert 0 }

def horizontalLines : List Line :=
  (List.range height).flatMap fun y =>
    (List.range (width - target + 1)).map fun x =>
      makeLine ((List.range target).map fun offset => index (x + offset) y)

def verticalLines : List Line :=
  (List.range (height - target + 1)).flatMap fun y =>
    (List.range width).map fun x =>
      makeLine ((List.range target).map fun offset => index x (y + offset))

def diagonalUpLines : List Line :=
  (List.range (height - target + 1)).flatMap fun y =>
    (List.range (width - target + 1)).map fun x =>
      makeLine ((List.range target).map fun offset => index (x + offset) (y + offset))

def diagonalDownLines : List Line :=
  (List.range (height - target + 1)).flatMap fun y =>
    (List.range (width - target + 1)).map fun x =>
      makeLine ((List.range target).map fun offset =>
        index (x + offset) (y + target - 1 - offset))

def lines : List Line :=
  horizontalLines ++ verticalLines ++ diagonalUpLines ++ diagonalDownLines

def allPoints : List Nat := List.range boardSize

def decodePoint (point : Nat) : Point :=
  { x := (point % width : Int) - 5, y := (point / width : Int) - 5 }

def encodePoint (point : Point) : Option Nat :=
  if -5 <= point.x ∧ point.x <= 6 ∧ -5 <= point.y ∧ point.y <= 5 then
    some ((point.y + 5).toNat * width + (point.x + 5).toNat)
  else
    none

def stonePoints (stones : Nat) : List Point :=
  (allPoints.filter fun point => contains stones point).map decodePoint

def pointContained (stones : Nat) (point : Point) : Bool :=
  match encodePoint point with
  | some encoded => contains stones encoded
  | none => false

def ruleDirections : List Direction :=
  [.horizontal, .vertical, .diagonalUp, .diagonalDown]

def hasWin (stones : Nat) : Bool :=
  let points := stonePoints stones
  points.any fun start =>
    ruleDirections.any fun direction =>
      (List.range target).all fun offset =>
        pointContained stones (linePoint start direction offset)

def winningMoves (stones blocked : Nat) : List Nat :=
  ((lines.filterMap fun line =>
    let missing := line.points.filter fun point => !contains stones point
    match missing with
    | [point] => if contains blocked point then none else some point
    | _ => none).eraseDups).filter fun point =>
      decide (point < boardSize) && !contains blocked point && hasWin (insert stones point)

def stoneCount (stones : Nat) : Nat :=
  allPoints.countP fun point => contains stones point

structure ModelState where
  black : Nat
  white : Nat
  outside : Nat
deriving BEq, Hashable, Repr

abbrev Choices := Std.HashMap ModelState Nat

structure ParsedCertificate where
  depth : Nat
  openingX : Nat
  openingY : Nat
  declaredEntries : Nat
  entries : List (ModelState × Nat)

def parseNat (raw : String) : Option Nat := raw.toNat?

def parseEntry (raw : String) : Option (ModelState × Nat) := do
  match raw.splitOn " " with
  | [b0, b1, b2, w0, w1, w2, outside, move] =>
      let b0 <- parseNat b0
      let b1 <- parseNat b1
      let b2 <- parseNat b2
      let w0 <- parseNat w0
      let w1 <- parseNat w1
      let w2 <- parseNat w2
      let outside <- parseNat outside
      let move <- parseNat move
      let black := b0 + Nat.shiftLeft b1 64 + Nat.shiftLeft b2 128
      let white := w0 + Nat.shiftLeft w1 64 + Nat.shiftLeft w2 128
      pure ({ black, white, outside }, move)
  | _ => none

def parseCertificate (raw : String) : Option ParsedCertificate := do
  match raw.splitOn "\n" with
  | format :: metadata :: declared :: rawEntries =>
      if format != "connectplay-g4-v1" then none else
      let (depth, openingX, openingY) <- match metadata.splitOn " " with
        | ["6", "5", "3", depth, openingX, openingY] => do
            pure (<- parseNat depth, <- parseNat openingX, <- parseNat openingY)
        | _ => none
      let declaredEntries <- parseNat declared
      let rawEntries := rawEntries.filter (fun line => !line.isEmpty)
      let entries <- rawEntries.mapM parseEntry
      pure { depth, openingX, openingY, declaredEntries, entries }
  | _ => none

structure MemoKey where
  fuel : Nat
  whiteTurn : Bool
  state : ModelState
deriving BEq, Hashable

abbrev Memo := Std.HashMap MemoKey Bool
abbrev VerifyM := StateM Memo

def memoized (key : MemoKey) (action : VerifyM Bool) : VerifyM Bool := do
  let memo <- get
  match memo.get? key with
  | some result => pure result
  | none =>
      let result <- action
      modify fun current => current.insert key result
      pure result

mutual
  def verifyBlack (choices : Choices) : Nat -> ModelState -> VerifyM Bool
    | 0, _ => pure false
    | fuel + 1, state => memoized { fuel := fuel + 1, whiteTurn := false, state } do
        let blocked := occupied state.black state.white
        if !(winningMoves state.black blocked).isEmpty then
          pure true
        else if stoneCount state.black >= 5 then
          pure false
        else
          let whiteThreats := winningMoves state.white blocked
          if whiteThreats.length > 1 then
            pure false
          else
            let move <- match whiteThreats with
              | [forced] => if isCore forced then pure (some forced) else pure none
              | [] => pure (choices.get? state)
              | _ => pure none
            match move with
            | none => pure false
            | some point =>
                if !isCore point || contains blocked point then
                  pure false
                else
                  let next := { state with black := insert state.black point }
                  if hasWin next.black then pure true else verifyWhite choices fuel next

  def verifyWhite (choices : Choices) : Nat -> ModelState -> VerifyM Bool
    | 0, _ => pure false
    | fuel + 1, state => memoized { fuel := fuel + 1, whiteTurn := true, state } do
        let blocked := occupied state.black state.white
        if !(winningMoves state.white blocked).isEmpty || state.outside + 1 >= target then
          pure false
        else
          let blackThreats := winningMoves state.black blocked
          if blackThreats.length > 1 then
            pure true
          else match blackThreats with
            | [forced] =>
                verifyBlack choices fuel
                  { state with
                    white := insert state.white forced
                    outside := state.outside + if isCore forced then 0 else 1 }
            | [] =>
                let passOk <- verifyBlack choices fuel { state with outside := state.outside + 1 }
                if !passOk then pure false else
                allPoints.allM (fun point =>
                  if contains blocked point then pure true else
                  let nextOutside := state.outside + if isCore point then 0 else 1
                  let next := { state with
                    white := insert state.white point
                    outside := nextOutside }
                  if nextOutside >= target || hasWin next.white then pure false
                  else verifyBlack choices fuel next)
            | _ => pure false
end

def checkParsed (certificate : ParsedCertificate) : Bool :=
  certificate.declaredEntries == certificate.entries.length &&
  certificate.entries.length == 43368 &&
  certificate.depth == 5 &&
  certificate.openingX == 2 &&
  certificate.openingY == 2 &&
  let choices := Std.HashMap.ofList certificate.entries
  choices.size == certificate.entries.length &&
  let opening := index 5 5
  let initial : ModelState := { black := insert 0 opening, white := 0, outside := 0 }
  (verifyWhite choices 10 initial (Std.HashMap.ofList [])).1

def checkCertificate (raw : String) : Bool :=
  match parseCertificate raw with
  | some certificate => checkParsed certificate
  | none => false

structure ClosureCertificate where
  depth : Nat
  openingX : Nat
  openingY : Nat
  declaredChoices : Nat
  declaredWhiteStates : Nat
  choices : List (ModelState × Nat)
  whiteStates : List ModelState
deriving Inhabited

def combineWords (w0 w1 w2 : Nat) : Nat :=
  w0 + Nat.shiftLeft w1 64 + Nat.shiftLeft w2 128

def parseChoice (raw : String) : Option (ModelState × Nat) := do
  match raw.splitOn " " with
  | ["C", b0, b1, b2, w0, w1, w2, outside, move] =>
      let b0 <- parseNat b0
      let b1 <- parseNat b1
      let b2 <- parseNat b2
      let w0 <- parseNat w0
      let w1 <- parseNat w1
      let w2 <- parseNat w2
      let outside <- parseNat outside
      let move <- parseNat move
      pure ({ black := combineWords b0 b1 b2, white := combineWords w0 w1 w2, outside }, move)
  | _ => none

def parseWhiteState (raw : String) : Option ModelState := do
  match raw.splitOn " " with
  | ["W", b0, b1, b2, w0, w1, w2, outside] =>
      let b0 <- parseNat b0
      let b1 <- parseNat b1
      let b2 <- parseNat b2
      let w0 <- parseNat w0
      let w1 <- parseNat w1
      let w2 <- parseNat w2
      let outside <- parseNat outside
      pure { black := combineWords b0 b1 b2, white := combineWords w0 w1 w2, outside }
  | _ => none

def parseClosureCertificate (raw : String) : Option ClosureCertificate := do
  match raw.splitOn "\n" with
  | format :: metadata :: declared :: rawEntries =>
      if format != "connectplay-g4-v2" then none else
      let (depth, openingX, openingY) <- match metadata.splitOn " " with
        | ["6", "5", "3", depth, openingX, openingY] => do
            pure (<- parseNat depth, <- parseNat openingX, <- parseNat openingY)
        | _ => none
      let (declaredChoices, declaredWhiteStates) <- match declared.splitOn " " with
        | [choices, whiteStates] => do pure (<- parseNat choices, <- parseNat whiteStates)
        | _ => none
      let rawEntries := rawEntries.filter (fun line => !line.isEmpty)
      let (rawChoices, rawWhiteStates) := rawEntries.partition (fun line => line.startsWith "C ")
      if !rawWhiteStates.all (fun line => line.startsWith "W ") then none else
      let choices <- rawChoices.mapM parseChoice
      let whiteStates <- rawWhiteStates.mapM parseWhiteState
      pure (ClosureCertificate.mk depth openingX openingY declaredChoices
        declaredWhiteStates choices whiteStates)
  | _ => none

abbrev WhiteSet := Std.HashMap ModelState Unit

def blackCovered (choices : Choices) (whiteSet : WhiteSet) (state : ModelState) : Bool :=
  let blocked := occupied state.black state.white
  if hasWin state.black then
    true
  else if hasWin state.white || stoneCount state.black >= 5 then
    false
  else
    let wins := winningMoves state.black blocked
    if !wins.isEmpty then
      true
    else
      let whiteThreats := winningMoves state.white blocked
      if whiteThreats.length > 1 then
        false
      else
        let move := match whiteThreats with
          | [forced] => if isCore forced then some forced else none
          | [] => choices.get? state
          | _ => none
        match move with
        | none => false
        | some point =>
            if !isCore point || contains blocked point then false else
            let next := { state with black := insert state.black point }
            hasWin next.black || whiteSet.contains next

def whiteMoveSafe (state : ModelState) (point : Nat) : Bool :=
  let blocked := occupied state.black state.white
  if contains blocked point then
    true
  else
    let nextOutside := state.outside + if isCore point then 0 else 1
    let nextWhite := insert state.white point
    nextOutside < target && !hasWin nextWhite

def whiteCovered (choices : Choices) (whiteSet : WhiteSet) (state : ModelState) : Bool :=
  let blocked := occupied state.black state.white
  if hasWin state.black then
    true
  else if hasWin state.white || !(winningMoves state.white blocked).isEmpty ||
      stoneCount state.black > 5 || state.outside + 1 >= target then
    false
  else
    let blackThreats := winningMoves state.black blocked
    if blackThreats.length > 1 then
      match blackThreats with
      | first :: second :: _ =>
          decide (first ≠ second) && allPoints.all (whiteMoveSafe state)
      | _ => false
    else match blackThreats with
      | [forced] =>
          allPoints.all (whiteMoveSafe state) &&
            blackCovered choices whiteSet
              { state with
                white := insert state.white forced
                outside := state.outside + if isCore forced then 0 else 1 }
      | [] =>
          blackCovered choices whiteSet { state with outside := state.outside + 1 } &&
          allPoints.all (fun point =>
            if contains blocked point then true else
            let nextOutside := state.outside + if isCore point then 0 else 1
            let next := { state with
              white := insert state.white point
              outside := nextOutside }
            nextOutside < target && !hasWin next.white && blackCovered choices whiteSet next)
      | _ => false

def checkClosureParsed (certificate : ClosureCertificate) : Bool :=
  certificate.declaredChoices == certificate.choices.length &&
  certificate.declaredWhiteStates == certificate.whiteStates.length &&
  certificate.choices.length == 43408 &&
  certificate.whiteStates.length == 43121 &&
  certificate.depth == 5 &&
  certificate.openingX == 2 &&
  certificate.openingY == 2 &&
  let choices := Std.HashMap.ofList certificate.choices
  let whiteSet : WhiteSet := Std.HashMap.unitOfList certificate.whiteStates
  choices.size == certificate.choices.length &&
  whiteSet.size == certificate.whiteStates.length &&
  let opening := index 5 5
  let initial : ModelState := { black := insert 0 opening, white := 0, outside := 0 }
  whiteSet.contains initial && certificate.whiteStates.all (whiteCovered choices whiteSet)

def checkClosureCertificate (raw : String) : Bool :=
  match parseClosureCertificate raw with
  | some certificate => checkClosureParsed certificate
  | none => false

end ConnectPlay.FourInRowModel
