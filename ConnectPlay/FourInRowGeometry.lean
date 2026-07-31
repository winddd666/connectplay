import ConnectPlay.FourInRowModel
import ConnectPlay.Rules

namespace ConnectPlay.FourInRowGeometry

open FourInRowModel

def InCore (point : Point) : Prop :=
  -2 <= point.x ∧ point.x <= 3 ∧ -2 <= point.y ∧ point.y <= 2

def InHalo (point : Point) : Prop :=
  -5 <= point.x ∧ point.x <= 6 ∧ -5 <= point.y ∧ point.y <= 5

instance (point : Point) : Decidable (InCore point) := by
  unfold InCore
  infer_instance

instance (point : Point) : Decidable (InHalo point) := by
  unfold InHalo
  infer_instance

def decode (point : Nat) : Point :=
  decodePoint point

def encode (point : Point) : Option Nat :=
  encodePoint point

theorem decode_injective {left right : Nat} (equal : decode left = decode right) :
    left = right := by
  have xEqual := congrArg Point.x equal
  have yEqual := congrArg Point.y equal
  simp [decode, decodePoint, width] at xEqual yEqual
  omega

theorem encode_of_halo (point : Point) (halo : InHalo point) :
    ∃ index, index < boardSize ∧ encode point = some index ∧ decode index = point := by
  rcases halo with ⟨minX, maxX, minY, maxY⟩
  let x := (point.x + 5).toNat
  let y := (point.y + 5).toNat
  have xBound : x < width := by
    dsimp [x, width]
    omega
  have yBound : y < height := by
    dsimp [y, height]
    omega
  let encoded := y * width + x
  refine ⟨encoded, ?_, ?_, ?_⟩
  · dsimp [encoded, boardSize, width, height]
    omega
  · simp [encode, encodePoint, minX, maxX, minY, maxY, encoded, x, y]
  · have modulo : encoded % width = x := by
      simp [encoded, Nat.add_mod, Nat.mod_eq_of_lt xBound]
    have quotient : encoded / width = y := by
      dsimp [encoded]
      simp [width] at xBound ⊢
      omega
    cases point with
    | mk pointX pointY =>
      simp_all [decode, decodePoint, x, y]
      constructor <;> omega

theorem encode_decode {point : Nat} (bound : point < boardSize) :
    encode (decode point) = some point := by
  have moduloBound : point % width < width := Nat.mod_lt _ (by decide)
  have quotientBound : point / width < height := by
    simp [boardSize, width, height] at bound ⊢
    omega
  have halo : InHalo (decode point) := by
    simp [width, height] at moduloBound quotientBound
    simp [InHalo, decode, decodePoint, width]
    omega
  obtain ⟨encoded, _, encodedEq, decodedEq⟩ := encode_of_halo (decode point) halo
  rw [encodedEq]
  congr
  exact decode_injective decodedEq

theorem encode_eq_none_iff (point : Point) : encode point = none ↔ ¬InHalo point := by
  simp [encode, encodePoint, InHalo]

theorem encode_eq_some_properties {point : Point} {encoded : Nat}
    (equal : encode point = some encoded) :
    encoded < boardSize ∧ decode encoded = point := by
  by_cases halo : InHalo point
  · obtain ⟨canonical, bound, canonicalEq, decoded⟩ := encode_of_halo point halo
    rw [canonicalEq] at equal
    cases equal
    exact ⟨bound, decoded⟩
  · simp_all [encode, encodePoint, InHalo]

theorem decode_mem_halo {point : Nat} (bound : point < boardSize) :
    InHalo (decode point) := by
  have moduloBound : point % width < width := Nat.mod_lt _ (by decide)
  have quotientBound : point / width < height := by
    simp [boardSize, width, height] at bound ⊢
    omega
  simp [width, height] at moduloBound quotientBound
  simp [InHalo, decode, decodePoint, width]
  omega

theorem decode_mem_core {point : Nat} (core : isCore point = true) :
    InCore (decode point) := by
  simp only [isCore, Bool.and_eq_true, decide_eq_true_eq] at core
  rcases core with ⟨⟨⟨minX, maxX⟩, minY⟩, maxY⟩
  simp [width, coreMinX, coreMaxX, coreMinY, coreMaxY] at minX maxX minY maxY
  simp [InCore, decode, decodePoint, width]
  omega

theorem isCore_decode_iff {point : Nat} (bound : point < boardSize) :
    isCore point = true ↔ InCore (decode point) := by
  constructor
  · exact decode_mem_core
  · intro core
    rcases core with ⟨minX, maxX, minY, maxY⟩
    have moduloBound : point % width < width := Nat.mod_lt _ (by decide)
    have quotientBound : point / width < height := by
      simp [boardSize, width, height] at bound ⊢
      omega
    simp [isCore, Bool.and_eq_true, decode, decodePoint, width, coreMinX,
      coreMaxX, coreMinY, coreMaxY] at minX maxX minY maxY ⊢
    omega

theorem mem_stonePoints_iff {stones : Nat} {point : Point} :
    point ∈ stonePoints stones ↔
      ∃ index, index < boardSize ∧ contains stones index = true ∧ decode index = point := by
  simp [stonePoints, allPoints, decode]
  simp [and_assoc]

theorem pointContained_eq_true_iff {stones : Nat} {point : Point} :
    pointContained stones point = true ↔ point ∈ stonePoints stones := by
  cases encodedEq : encode point with
  | none =>
      have rawEq : encodePoint point = none := by simpa [encode] using encodedEq
      constructor
      · simp [pointContained, rawEq]
      · intro member
        obtain ⟨index, bound, _, decoded⟩ := mem_stonePoints_iff.mp member
        have recoded := encode_decode bound
        rw [decoded, encodedEq] at recoded
        simp at recoded
  | some encoded =>
      have rawEq : encodePoint point = some encoded := by simpa [encode] using encodedEq
      obtain ⟨encodedBound, decoded⟩ := encode_eq_some_properties encodedEq
      constructor
      · intro contained
        apply mem_stonePoints_iff.mpr
        exact ⟨encoded, encodedBound, by simpa [pointContained, rawEq] using contained,
          decoded⟩
      · intro member
        obtain ⟨index, _, contained, indexDecoded⟩ := mem_stonePoints_iff.mp member
        have indexEq : index = encoded :=
          decode_injective (indexDecoded.trans decoded.symm)
        subst index
        simpa [pointContained, rawEq] using contained

theorem contains_insert (stones point query : Nat) :
    contains (insert stones point) query =
      (contains stones query || decide (point = query)) := by
  simp [FourInRowModel.contains, FourInRowModel.insert, FourInRowModel.bit,
    Nat.testBit_or, Nat.testBit_two_pow]

private theorem countP_contains_insert {stones point : Nat} {items : List Nat}
    (nodup : items.Nodup) (member : point ∈ items)
    (empty : contains stones point = false) :
    items.countP (contains (insert stones point)) =
      items.countP (contains stones) + 1 := by
  induction items with
  | nil => simp at member
  | cons head tail inductionHypothesis =>
      have nodupParts : head ∉ tail ∧ tail.Nodup := by
        simpa only [List.nodup_cons] using nodup
      by_cases headEq : head = point
      · subst head
        have tailCounts :
            tail.countP (contains (insert stones point)) =
              tail.countP (contains stones) := by
          apply List.countP_congr
          intro query queryMember
          have pointNeQuery : point ≠ query := by
            intro equal
            apply nodupParts.1
            simpa [equal] using queryMember
          rw [contains_insert]
          simp [pointNeQuery]
        simp only [List.countP_cons]
        rw [tailCounts, contains_insert]
        simp [empty]
      · have pointInTail : point ∈ tail := by
          rcases List.mem_cons.mp member with equal | inTail
          · exact False.elim (headEq equal.symm)
          · exact inTail
        have tailCounts := inductionHypothesis nodupParts.2 pointInTail
        have pointNeHead : point ≠ head := fun equal => headEq equal.symm
        have headValue :
            contains (insert stones point) head = contains stones head := by
          rw [contains_insert]
          simp [pointNeHead]
        simp only [List.countP_cons]
        rw [headValue, tailCounts]
        omega

theorem stoneCount_insert_of_empty {stones point : Nat}
    (pointBound : point < boardSize) (empty : contains stones point = false) :
    stoneCount (insert stones point) = stoneCount stones + 1 := by
  apply countP_contains_insert
  · exact List.nodup_range
  · simp [allPoints, pointBound]
  · exact empty

def encodeStones : List Point -> Nat
  | [] => 0
  | point :: rest =>
      match encode point with
      | some encoded => insert (encodeStones rest) encoded
      | none => encodeStones rest

theorem contains_encodeStones_iff {stones : List Point} {query : Nat}
    (queryBound : query < boardSize) :
    contains (encodeStones stones) query = true ↔ decode query ∈ stones := by
  induction stones with
  | nil => simp [encodeStones, contains]
  | cons point rest inductionHypothesis =>
      cases encodedEq : encode point with
      | none =>
          have notHalo : ¬InHalo point := (encode_eq_none_iff point).mp encodedEq
          have queryHalo : InHalo (decode query) := decode_mem_halo queryBound
          have notEqual : decode query ≠ point := by
            intro equal
            apply notHalo
            simpa [equal] using queryHalo
          simp [encodeStones, encodedEq, inductionHypothesis, notEqual]
      | some encoded =>
          obtain ⟨encodedBound, decoded⟩ := encode_eq_some_properties encodedEq
          have indexIff : encoded = query ↔ decode query = point := by
            constructor
            · intro equal
              simpa [equal] using decoded
            · intro equal
              apply decode_injective
              exact decoded.trans equal.symm
          simp [encodeStones, encodedEq, contains_insert, inductionHypothesis, indexIff,
            or_comm]

theorem mem_stonePoints_encodeStones_iff {stones : List Point} {point : Point} :
    point ∈ stonePoints (encodeStones stones) ↔ point ∈ stones ∧ InHalo point := by
  constructor
  · intro member
    obtain ⟨encoded, bound, contained, decoded⟩ := mem_stonePoints_iff.mp member
    have actualMember : decode encoded ∈ stones :=
      (contains_encodeStones_iff bound).mp contained
    exact ⟨by simpa [decoded] using actualMember, by simpa [decoded] using decode_mem_halo bound⟩
  · rintro ⟨member, halo⟩
    obtain ⟨encoded, bound, _, decoded⟩ := encode_of_halo point halo
    apply mem_stonePoints_iff.mpr
    refine ⟨encoded, bound, ?_, decoded⟩
    exact (contains_encodeStones_iff bound).mpr (by simpa [decoded] using member)

theorem hasWin_eq_true_iff (stones : Nat) :
    hasWin stones = true ↔ HasWin 4 (stonePoints stones) := by
  constructor
  · intro modelWin
    simp only [hasWin, List.any_eq_true, List.all_eq_true,
      pointContained_eq_true_iff] at modelWin
    obtain ⟨start, startMem, direction, directionMem, points⟩ := modelWin
    refine ⟨start, direction, ?_⟩
    intro offset offsetBound
    exact points offset (by simpa [target] using offsetBound)
  · rintro ⟨start, direction, points⟩
    have startMem : start ∈ stonePoints stones := by
      simpa using points 0 (by omega)
    simp only [hasWin, List.any_eq_true, List.all_eq_true,
      pointContained_eq_true_iff]
    refine ⟨start, startMem, direction, ?_, ?_⟩
    · cases direction <;> simp [ruleDirections]
    · intro offset offsetMem
      exact points offset (by simpa [target] using offsetMem)

theorem mem_winningMoves_properties {stones blocked point : Nat}
    (member : point ∈ winningMoves stones blocked) :
    point < boardSize ∧ contains blocked point = false ∧ hasWin (insert stones point) = true := by
  simp only [winningMoves, List.mem_filter] at member
  rcases member with ⟨_, properties⟩
  simp only [Bool.and_eq_true, decide_eq_true_eq] at properties
  rcases properties with ⟨⟨bound, empty⟩, win⟩
  have emptyPoint : contains blocked point = false := by
    cases value : contains blocked point <;> simp_all
  exact ⟨bound, emptyPoint, win⟩

theorem core_subset_halo {point : Point} (core : InCore point) : InHalo point := by
  rcases core with ⟨minX, maxX, minY, maxY⟩
  exact ⟨by omega, by omega, by omega, by omega⟩

def outsideCount (stones : List Point) : Nat :=
  stones.countP fun point => decide (¬InCore point)

theorem four_le_length_of_distinct_members {items : List Point} {a b c d : Point}
    (ab : a ≠ b) (ac : a ≠ c) (ad : a ≠ d) (bc : b ≠ c) (bd : b ≠ d) (cd : c ≠ d)
    (aMem : a ∈ items) (bMem : b ∈ items) (cMem : c ∈ items) (dMem : d ∈ items) :
    4 <= items.length := by
  obtain ⟨ai, aiBound, aiValue⟩ := List.mem_iff_getElem.mp aMem
  obtain ⟨bi, biBound, biValue⟩ := List.mem_iff_getElem.mp bMem
  obtain ⟨ci, ciBound, ciValue⟩ := List.mem_iff_getElem.mp cMem
  obtain ⟨di, diBound, diValue⟩ := List.mem_iff_getElem.mp dMem
  have aiNeBi : ai ≠ bi := by
    intro equal
    apply ab
    subst bi
    exact aiValue.symm.trans biValue
  have aiNeCi : ai ≠ ci := by
    intro equal
    apply ac
    subst ci
    exact aiValue.symm.trans ciValue
  have aiNeDi : ai ≠ di := by
    intro equal
    apply ad
    subst di
    exact aiValue.symm.trans diValue
  have biNeCi : bi ≠ ci := by
    intro equal
    apply bc
    subst ci
    exact biValue.symm.trans ciValue
  have biNeDi : bi ≠ di := by
    intro equal
    apply bd
    subst di
    exact biValue.symm.trans diValue
  have ciNeDi : ci ≠ di := by
    intro equal
    apply cd
    subst di
    exact ciValue.symm.trans diValue
  omega

theorem line_mem_halo_of_core
    {start : Point} {direction : Direction} {coreOffset offset : Nat}
    (coreOffsetBound : coreOffset < 4) (offsetBound : offset < 4)
    (core : InCore (linePoint start direction coreOffset)) :
    InHalo (linePoint start direction offset) := by
  rcases core with ⟨minX, maxX, minY, maxY⟩
  cases direction <;>
    simp [InHalo, linePoint, Direction.dx, Direction.dy] at minX maxX minY maxY ⊢ <;>
    omega

theorem hasWin_encodeStones_of_actual_win {stones : List Point}
    (actualWin : HasWin 4 stones) (outsideBound : outsideCount stones < 4) :
    hasWin (encodeStones stones) = true := by
  rcases actualWin with ⟨start, direction, points⟩
  have point0 := points 0 (by omega)
  have point1 := points 1 (by omega)
  have point2 := points 2 (by omega)
  have point3 := points 3 (by omega)
  have someCore : ∃ offset, offset < 4 ∧ InCore (linePoint start direction offset) := by
    by_cases existsCore : ∃ offset, offset < 4 ∧ InCore (linePoint start direction offset)
    · exact existsCore
    have noCore : ∀ offset, offset < 4 -> ¬InCore (linePoint start direction offset) := by
      simpa only [not_exists, not_and] using existsCore
    have outside0 : ¬InCore (linePoint start direction 0) := noCore 0 (by omega)
    have outside1 : ¬InCore (linePoint start direction 1) := noCore 1 (by omega)
    have outside2 : ¬InCore (linePoint start direction 2) := noCore 2 (by omega)
    have outside3 : ¬InCore (linePoint start direction 3) := noCore 3 (by omega)
    let filtered := stones.filter fun point => decide (¬InCore point)
    have mem0 : linePoint start direction 0 ∈ filtered := by
      apply List.mem_filter.mpr
      have startOutside : ¬InCore start := by simpa using outside0
      exact ⟨point0, by simpa using startOutside⟩
    have mem1 : linePoint start direction 1 ∈ filtered := by
      apply List.mem_filter.mpr
      exact ⟨point1, by simp [outside1]⟩
    have mem2 : linePoint start direction 2 ∈ filtered := by
      apply List.mem_filter.mpr
      exact ⟨point2, by simp [outside2]⟩
    have mem3 : linePoint start direction 3 ∈ filtered := by
      apply List.mem_filter.mpr
      exact ⟨point3, by simp [outside3]⟩
    have injective := linePoint_injective start direction
    have fourOutside : 4 <= filtered.length := four_le_length_of_distinct_members
      (fun equal => by have := injective equal; omega)
      (fun equal => by have := injective equal; omega)
      (fun equal => by have := injective equal; omega)
      (fun equal => by have := injective equal; omega)
      (fun equal => by have := injective equal; omega)
      (fun equal => by have := injective equal; omega)
      mem0 mem1 mem2 mem3
    rw [outsideCount, List.countP_eq_length_filter] at outsideBound
    dsimp [filtered] at fourOutside
    omega
  obtain ⟨coreOffset, coreOffsetBound, core⟩ := someCore
  apply (hasWin_eq_true_iff (encodeStones stones)).mpr
  refine ⟨start, direction, ?_⟩
  intro offset offsetBound
  apply mem_stonePoints_encodeStones_iff.mpr
  exact ⟨points offset offsetBound,
    line_mem_halo_of_core coreOffsetBound offsetBound core⟩

theorem actual_win_of_hasWin_encodeStones {stones : List Point}
    (modelWin : hasWin (encodeStones stones) = true) : HasWin 4 stones := by
  obtain ⟨start, direction, points⟩ :=
    (hasWin_eq_true_iff (encodeStones stones)).mp modelWin
  refine ⟨start, direction, ?_⟩
  intro offset offsetBound
  exact (mem_stonePoints_encodeStones_iff.mp (points offset offsetBound)).1

def modelOf (state : GameState) : ModelState :=
  { black := encodeStones state.black
    white := encodeStones state.white
    outside := outsideCount state.white }

theorem modelOf_play_black {state : GameState} (blackTurn : state.toMove = .black)
    {point : Nat} (pointBound : point < boardSize) :
    modelOf (state.play (decode point)) =
      { modelOf state with black := insert (modelOf state).black point } := by
  have encoded := encode_decode pointBound
  simp [modelOf, GameState.play, blackTurn, encodeStones, encoded]

theorem modelOf_play_white_encoded {state : GameState} (whiteTurn : state.toMove = .white)
    {point : Point} {encoded : Nat} (encodedEq : encode point = some encoded) :
    modelOf (state.play point) =
      { modelOf state with
        white := insert (modelOf state).white encoded
        outside := (modelOf state).outside + if isCore encoded then 0 else 1 } := by
  obtain ⟨encodedBound, decoded⟩ := encode_eq_some_properties encodedEq
  have coreIff := isCore_decode_iff encodedBound
  have pointCoreIff : isCore encoded = true ↔ InCore point := by simpa [decoded] using coreIff
  by_cases core : isCore encoded = true
  · have pointCore := pointCoreIff.mp core
    simp [modelOf, GameState.play, whiteTurn, encodeStones, encodedEq, outsideCount,
      core, pointCore]
  · have pointNotCore : ¬InCore point := by
      intro pointCore
      exact core (pointCoreIff.mpr pointCore)
    simp [modelOf, GameState.play, whiteTurn, encodeStones, encodedEq, outsideCount,
      core, pointNotCore]

theorem modelOf_play_white_outside {state : GameState} (whiteTurn : state.toMove = .white)
    {point : Point} (outside : encode point = none) :
    modelOf (state.play point) = { modelOf state with outside := (modelOf state).outside + 1 } := by
  have notHalo := (encode_eq_none_iff point).mp outside
  have notCore : ¬InCore point := fun core => notHalo (core_subset_halo core)
  simp [modelOf, GameState.play, whiteTurn, encodeStones, outside, outsideCount, notCore]

theorem decoded_is_legal {state : GameState} {point : Nat}
    (pointBound : point < boardSize)
    (empty : contains (FourInRowModel.occupied (modelOf state).black (modelOf state).white)
      point = false) :
    state.IsLegalMove (decode point) := by
  simp only [GameState.IsLegalMove, GameState.occupied, List.mem_append, not_or]
  constructor
  · intro blackMember
    have occupiedPoint : contains (encodeStones state.black) point = true :=
      (contains_encodeStones_iff pointBound).mpr blackMember
    simp [modelOf, FourInRowModel.occupied, contains, Nat.testBit_or] at empty
    unfold contains at occupiedPoint
    exact Bool.noConfusion (occupiedPoint.symm.trans empty.1)
  · intro whiteMember
    have occupiedPoint : contains (encodeStones state.white) point = true :=
      (contains_encodeStones_iff pointBound).mpr whiteMember
    simp [modelOf, FourInRowModel.occupied, contains, Nat.testBit_or] at empty
    unfold contains at occupiedPoint
    exact Bool.noConfusion (occupiedPoint.symm.trans empty.2)

theorem encoded_is_empty_of_legal {state : GameState} {point : Point} {encoded : Nat}
    (legal : state.IsLegalMove point) (encodedEq : encode point = some encoded) :
    contains (FourInRowModel.occupied (modelOf state).black (modelOf state).white)
      encoded = false := by
  obtain ⟨encodedBound, decoded⟩ := encode_eq_some_properties encodedEq
  have legalParts : point ∉ state.black ∧ point ∉ state.white := by
    simpa [GameState.IsLegalMove, GameState.occupied] using legal
  have blackEmpty : contains (encodeStones state.black) encoded = false := by
    cases value : contains (encodeStones state.black) encoded with
    | false => rfl
    | true =>
        have member := (contains_encodeStones_iff encodedBound).mp value
        exact False.elim (legalParts.1 (by simpa [decoded] using member))
  have whiteEmpty : contains (encodeStones state.white) encoded = false := by
    cases value : contains (encodeStones state.white) encoded with
    | false => rfl
    | true =>
        have member := (contains_encodeStones_iff encodedBound).mp value
        exact False.elim (legalParts.2 (by simpa [decoded] using member))
  unfold contains at blackEmpty whiteEmpty
  simp [modelOf, FourInRowModel.occupied, contains, Nat.testBit_or, blackEmpty,
    whiteEmpty]

theorem white_has_not_won_of_model {state : GameState}
    (outsideBound : (modelOf state).outside < 4)
    (modelNoWin : hasWin (modelOf state).white = false) :
    ¬state.HasWinner 4 .white := by
  intro actualWin
  have modelWin : hasWin (encodeStones state.white) = true :=
    hasWin_encodeStones_of_actual_win actualWin (by simpa [modelOf] using outsideBound)
  have modelNoWin' : hasWin (encodeStones state.white) = false := by
    simpa [modelOf] using modelNoWin
  exact Bool.noConfusion (modelWin.symm.trans modelNoWin')

theorem black_has_won_of_model {state : GameState}
    (modelWin : hasWin (modelOf state).black = true) :
    state.HasWinner 4 .black := by
  show HasWin 4 state.black
  exact actual_win_of_hasWin_encodeStones (by simpa [modelOf] using modelWin)

end ConnectPlay.FourInRowGeometry
