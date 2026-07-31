import ConnectPlay.FourInRowGeometry
import ConnectPlay.Strategy
import Std.Data.HashMap.Lemmas

namespace ConnectPlay.FourInRowSoundness

open FourInRowGeometry FourInRowModel

deriving instance ReflBEq, LawfulBEq for ModelState

def candidateMove (choices : Choices) (state : ModelState) : Option Nat :=
  let blocked := FourInRowModel.occupied state.black state.white
  match winningMoves state.white blocked with
  | [forced] => if isCore forced then some forced else none
  | [] => choices.get? state
  | _ => none

theorem immediate_black_response {state : GameState}
    (whiteTurn : state.toMove = .white) {whitePoint : Point}
    {winningPoint : Nat} (winningMember : winningPoint ∈ winningMoves (modelOf state).black
      (FourInRowModel.occupied (modelOf state).black (modelOf state).white))
    (different : decode winningPoint ≠ whitePoint) :
    ∃ point, (state.play whitePoint).IsLegalMove point ∧
      ((state.play whitePoint).play point).HasWinner 4 .black := by
  obtain ⟨pointBound, empty, pointWins⟩ := mem_winningMoves_properties winningMember
  have legalBefore : state.IsLegalMove (decode winningPoint) :=
    decoded_is_legal pointBound empty
  have legalParts :
      decode winningPoint ∉ state.black ∧ decode winningPoint ∉ state.white := by
    simpa [GameState.IsLegalMove, GameState.occupied] using legalBefore
  have legalAfter : (state.play whitePoint).IsLegalMove (decode winningPoint) := by
    simp [GameState.IsLegalMove, GameState.occupied, GameState.play, whiteTurn,
      legalParts.1, legalParts.2, different]
  have blackTurn : (state.play whitePoint).toMove = .black := by
    simp [GameState.play, whiteTurn]
  refine ⟨decode winningPoint, legalAfter, ?_⟩
  apply black_has_won_of_model
  rw [modelOf_play_black blackTurn pointBound]
  simpa [modelOf, GameState.play, whiteTurn] using pointWins

theorem white_move_safe_encoded {state : GameState}
    (allSafe : allPoints.all (whiteMoveSafe (modelOf state)) = true)
    {point : Point} {encoded : Nat} (legal : state.IsLegalMove point)
    (encodedEq : encode point = some encoded) :
    (modelOf state).outside + (if isCore encoded then 0 else 1) < target ∧
      hasWin (insert (modelOf state).white encoded) = false := by
  obtain ⟨encodedBound, _⟩ := encode_eq_some_properties encodedEq
  have encodedMember : encoded ∈ allPoints := by
    simp [allPoints, encodedBound]
  have safe := List.all_eq_true.mp allSafe encoded encodedMember
  have empty := encoded_is_empty_of_legal legal encodedEq
  simp [whiteMoveSafe, empty] at safe
  exact safe

theorem white_has_not_won_after_move {state : GameState}
    (whiteTurn : state.toMove = .white)
    (modelWhiteNoWin : hasWin (modelOf state).white = false)
    (outsideNextBound : (modelOf state).outside + 1 < target)
    (allSafe : allPoints.all (whiteMoveSafe (modelOf state)) = true)
    {point : Point} (legal : state.IsLegalMove point) :
    ¬(state.play point).HasWinner 4 .white := by
  cases encodedEq : encode point with
  | none =>
      have afterEq := modelOf_play_white_outside whiteTurn encodedEq
      apply white_has_not_won_of_model
      · rw [afterEq]
        simpa [target] using outsideNextBound
      · rw [afterEq]
        exact modelWhiteNoWin
  | some encoded =>
      have safe := white_move_safe_encoded allSafe legal encodedEq
      have afterEq := modelOf_play_white_encoded whiteTurn encodedEq
      apply white_has_not_won_of_model
      · rw [afterEq]
        simpa [target] using safe.1
      · rw [afterEq]
        exact safe.2

def BlackContinuation (choices : Choices) (whiteSet : WhiteSet)
    (state : GameState) : Prop :=
  blackCovered choices whiteSet (modelOf state) = true ∨
    ∃ point, state.IsLegalMove point ∧
      (state.play point).HasWinner 4 .black

theorem whiteCovered_response {choices : Choices} {whiteSet : WhiteSet}
    {state : GameState} (whiteTurn : state.toMove = .white)
    (covered : whiteCovered choices whiteSet (modelOf state) = true) :
    state.HasWinner 4 .black ∨
      (stoneCount (modelOf state).black ≤ 5 ∧
        ¬state.HasWinner 4 .white ∧
        ∀ point, state.IsLegalMove point ->
          ¬(state.play point).HasWinner 4 .white ∧
            BlackContinuation choices whiteSet (state.play point)) := by
  let model := modelOf state
  by_cases blackWon : hasWin model.black = true
  · exact Or.inl (black_has_won_of_model (by simpa [model] using blackWon))
  have blackNotWon : hasWin model.black = false := by
    cases value : hasWin model.black <;> simp_all
  simp [whiteCovered, model, blackNotWon] at covered
  rcases covered with
    ⟨⟨⟨⟨modelWhiteNoWin, _whiteWinsEmpty⟩, blackCountBound⟩,
      outsideNextBound⟩, threatCovered⟩
  have currentWhiteNotWon : ¬state.HasWinner 4 .white := by
    apply white_has_not_won_of_model
    · simp [target] at outsideNextBound ⊢
      omega
    · simpa [model] using modelWhiteNoWin
  refine Or.inr ⟨by simpa [model] using blackCountBound, currentWhiteNotWon, ?_⟩
  let blocked := FourInRowModel.occupied model.black model.white
  let blackThreats := winningMoves model.black blocked
  change (if 1 < blackThreats.length then
      (match blackThreats with
      | first :: second :: _ =>
          !decide (first = second) && allPoints.all (whiteMoveSafe model)
      | _ => false) = true
    else
      (match blackThreats with
      | [forced] =>
          allPoints.all (whiteMoveSafe model) &&
            blackCovered choices whiteSet
              { model with
                white := insert model.white forced
                outside := model.outside + if isCore forced then 0 else 1 }
      | [] =>
          blackCovered choices whiteSet { model with outside := model.outside + 1 } &&
            allPoints.all fun point =>
              contains blocked point ||
                decide (model.outside + (if isCore point then 0 else 1) < target) &&
                  !hasWin (insert model.white point) &&
                    blackCovered choices whiteSet
                      { model with
                        white := insert model.white point
                        outside := model.outside + if isCore point then 0 else 1 }
      | _ => false) = true) at threatCovered
  by_cases many : 1 < blackThreats.length
  · simp only [if_pos many] at threatCovered
    cases threatsEq : blackThreats with
    | nil => simp [threatsEq] at many
    | cons first rest =>
        cases restEq : rest with
        | nil => simp [threatsEq, restEq] at many
        | cons second tail =>
            have threatData : first ≠ second ∧
                allPoints.all (whiteMoveSafe model) = true := by
              simpa [threatsEq, restEq] using threatCovered
            have firstNeSecond := threatData.1
            have allSafe := threatData.2
            have firstMember : first ∈ blackThreats := by
              simp [threatsEq, restEq]
            have secondMember : second ∈ blackThreats := by
              simp [threatsEq, restEq]
            intro whitePoint whiteLegal
            have afterWhiteNotWon := white_has_not_won_after_move whiteTurn
              (by simpa [model] using modelWhiteNoWin)
              (by simpa [model] using outsideNextBound)
              (by simpa [model] using allSafe) whiteLegal
            refine ⟨afterWhiteNotWon, Or.inr ?_⟩
            by_cases takesFirst : decode first = whitePoint
            · have leavesSecond : decode second ≠ whitePoint := by
                intro takesSecond
                apply firstNeSecond
                exact decode_injective (takesFirst.trans takesSecond.symm)
              apply immediate_black_response whiteTurn
                (by simpa [blackThreats, blocked, model] using secondMember) leavesSecond
            · apply immediate_black_response whiteTurn
                (by simpa [blackThreats, blocked, model] using firstMember) takesFirst
  · simp only [if_neg many] at threatCovered
    cases threatsEq : blackThreats with
    | nil =>
        have noThreatCovered :
            blackCovered choices whiteSet { model with outside := model.outside + 1 } = true ∧
              allPoints.all (fun point =>
                contains blocked point ||
                  decide (model.outside + (if isCore point then 0 else 1) < target) &&
                    !hasWin (insert model.white point) &&
                      blackCovered choices whiteSet
                        { model with
                          white := insert model.white point
                          outside := model.outside + if isCore point then 0 else 1 }) = true := by
          simpa only [threatsEq, Bool.and_eq_true] using threatCovered
        have allSafe : allPoints.all (whiteMoveSafe model) = true := by
          apply List.all_eq_true.mpr
          intro point pointMember
          have pointCovered :=
            List.all_eq_true.mp noThreatCovered.2 point pointMember
          by_cases occupied : contains blocked point = true
          · simp [whiteMoveSafe, model, blocked, occupied]
          · have occupiedFalse : contains blocked point = false := by
              cases value : contains blocked point <;> simp_all
            simp only [occupiedFalse, Bool.false_or, Bool.and_eq_true,
              decide_eq_true_eq] at pointCovered
            rcases pointCovered with ⟨⟨pointOutsideBound, pointNoWin⟩, _⟩
            simp [whiteMoveSafe, model, blocked, occupiedFalse, pointOutsideBound,
              pointNoWin]
        intro whitePoint whiteLegal
        have afterWhiteNotWon := white_has_not_won_after_move whiteTurn
          (by simpa [model] using modelWhiteNoWin)
          (by simpa [model] using outsideNextBound)
          (by simpa [model] using allSafe) whiteLegal
        refine ⟨afterWhiteNotWon, Or.inl ?_⟩
        cases encodedEq : encode whitePoint with
        | none =>
            rw [modelOf_play_white_outside whiteTurn encodedEq]
            simpa [model] using noThreatCovered.1
        | some encoded =>
            obtain ⟨encodedBound, _⟩ := encode_eq_some_properties encodedEq
            have encodedMember : encoded ∈ allPoints := by
              simp [allPoints, encodedBound]
            have pointCovered :=
              List.all_eq_true.mp noThreatCovered.2 encoded encodedMember
            have empty := encoded_is_empty_of_legal whiteLegal encodedEq
            have modelEmpty : contains blocked encoded = false := by
              simpa [model, blocked] using empty
            simp only [modelEmpty, Bool.false_or, Bool.and_eq_true,
              decide_eq_true_eq] at pointCovered
            rw [modelOf_play_white_encoded whiteTurn encodedEq]
            simpa [model] using pointCovered.2
    | cons forced rest =>
        cases restEq : rest with
        | nil =>
            have forcedMember : forced ∈ blackThreats := by
              simp [threatsEq, restEq]
            obtain ⟨forcedBound, _, _⟩ := mem_winningMoves_properties
              (by simpa [blackThreats, blocked, model] using forcedMember)
            have forcedData :
                allPoints.all (whiteMoveSafe model) = true ∧
                  blackCovered choices whiteSet
                    { model with
                      white := insert model.white forced
                      outside := model.outside + if isCore forced then 0 else 1 } = true := by
              simpa only [threatsEq, restEq, Bool.and_eq_true] using threatCovered
            have allSafe := forcedData.1
            have forcedCovered := forcedData.2
            intro whitePoint whiteLegal
            have afterWhiteNotWon := white_has_not_won_after_move whiteTurn
              (by simpa [model] using modelWhiteNoWin)
              (by simpa [model] using outsideNextBound)
              (by simpa [model] using allSafe) whiteLegal
            refine ⟨afterWhiteNotWon, ?_⟩
            by_cases blocksForced : decode forced = whitePoint
            · apply Or.inl
              have encodedEq : encode whitePoint = some forced := by
                rw [← blocksForced]
                exact encode_decode forcedBound
              rw [modelOf_play_white_encoded whiteTurn encodedEq]
              simpa [model] using forcedCovered
            · apply Or.inr
              apply immediate_black_response whiteTurn
                (by simpa [blackThreats, blocked, model] using forcedMember) blocksForced
        | cons second tail =>
            have tooMany : 1 < blackThreats.length := by
              simp [threatsEq, restEq]
            exact (many tooMany).elim

theorem blackCovered_response {choices : Choices} {whiteSet : WhiteSet}
    {state : GameState} (blackTurn : state.toMove = .black)
    (covered : blackCovered choices whiteSet (modelOf state) = true) :
    state.HasWinner 4 .black ∨
      ∃ point, state.IsLegalMove point ∧
        ((state.play point).HasWinner 4 .black ∨
          (whiteSet.contains (modelOf (state.play point)) = true ∧
            stoneCount (modelOf (state.play point)).black =
              stoneCount (modelOf state).black + 1)) := by
  let model := modelOf state
  by_cases blackWon : hasWin model.black = true
  · exact Or.inl (black_has_won_of_model (by simpa [model] using blackWon))
  have blackNotWon : hasWin model.black = false := by
    cases value : hasWin model.black <;> simp_all
  have whiteNotWon : hasWin model.white = false := by
    cases whiteValue : hasWin model.white
    · rfl
    · simp [blackCovered, model, blackNotWon, whiteValue] at covered
  have countBound : stoneCount model.black < 5 := by
    by_cases bound : stoneCount model.black < 5
    · exact bound
    · have tooMany : stoneCount model.black >= 5 := by omega
      simp [blackCovered, model, blackNotWon, whiteNotWon, tooMany] at covered
  let blocked := FourInRowModel.occupied model.black model.white
  let wins := winningMoves model.black blocked
  by_cases noWins : wins = []
  · let whiteThreats := winningMoves model.white blocked
    have atMostOne : ¬whiteThreats.length > 1 := by
      intro many
      simp [blackCovered, model, blackNotWon, whiteNotWon, blocked, wins,
        noWins, whiteThreats, many] at covered
    let candidate : Option Nat := candidateMove choices model
    have candidateCovered :
        (match candidate with
        | none => false
        | some point =>
            isCore point && !contains blocked point &&
              (hasWin (insert model.black point) ||
                whiteSet.contains { model with black := insert model.black point })) = true := by
      have reducedCovered := covered
      simp [blackCovered, model, blackNotWon, whiteNotWon, blocked, wins, noWins,
        whiteThreats, atMostOne] at reducedCovered
      change stoneCount model.black < 5 ∧
        (match candidate with
        | none => false
        | some point =>
            isCore point && !contains blocked point &&
              (hasWin (insert model.black point) ||
                whiteSet.contains { model with black := insert model.black point })) = true
        at reducedCovered
      exact reducedCovered.2
    cases candidateEq : candidate with
    | none =>
        simp [candidateEq] at candidateCovered
    | some chosen =>
        have reduced :
            isCore chosen && !contains blocked chosen &&
              (hasWin (insert model.black chosen) ||
                whiteSet.contains { model with black := insert model.black chosen }) = true := by
          simpa [candidateEq] using candidateCovered
        simp only [Bool.and_eq_true] at reduced
        rcases reduced with ⟨⟨core, notOccupied⟩, result⟩
        have empty : contains blocked chosen = false := by
          cases value : contains blocked chosen <;> simp_all
        have chosenBound : chosen < boardSize := by
          simp [isCore, Bool.and_eq_true, decide_eq_true_eq, width, coreMinX,
            coreMaxX, coreMinY, coreMaxY] at core
          have decomposition := Nat.mod_add_div chosen 12
          simp [boardSize, width, height] at decomposition ⊢
          omega
        have afterEq := modelOf_play_black blackTurn chosenBound
        by_cases terminal : hasWin (insert model.black chosen) = true
        · refine Or.inr ⟨decode chosen, decoded_is_legal chosenBound ?_, ?_⟩
          · simpa [model, blocked] using empty
          · apply Or.inl
            apply black_has_won_of_model
            rw [afterEq]
            simpa [model] using terminal
        ·
          have nextMember :
              whiteSet.contains { model with black := insert model.black chosen } = true := by
            simp [terminal] at result
            exact result
          refine Or.inr ⟨decode chosen, decoded_is_legal chosenBound ?_, ?_⟩
          · simpa [model, blocked] using empty
          · apply Or.inr
            constructor
            · rw [afterEq]
              simpa [model] using nextMember
            · rw [afterEq]
              have blackEmpty : contains model.black chosen = false := by
                simp [blocked, FourInRowModel.occupied, contains, Nat.testBit_or] at empty
                exact empty.1
              simpa [model] using stoneCount_insert_of_empty chosenBound blackEmpty
  · obtain ⟨winningPoint, winningMember⟩ := List.exists_mem_of_ne_nil wins noWins
    obtain ⟨pointBound, empty, pointWins⟩ := mem_winningMoves_properties winningMember
    refine Or.inr ⟨decode winningPoint, decoded_is_legal pointBound ?_, Or.inl ?_⟩
    · simpa [model, blocked] using empty
    · apply black_has_won_of_model
      rw [modelOf_play_black blackTurn pointBound]
      simpa [model] using pointWins

theorem winningStrategy_of_member {choices : Choices} {whiteSet : WhiteSet}
    (closure : ∀ {model}, whiteSet.contains model = true ->
      whiteCovered choices whiteSet model = true)
    {state : GameState} (whiteTurn : state.toMove = .white)
    (member : whiteSet.contains (modelOf state) = true) :
    WinningStrategy 4 .black state := by
  have covered := closure member
  rcases whiteCovered_response whiteTurn covered with blackWon | response
  · exact WinningStrategy.won blackWon
  · rcases response with ⟨blackCountBound, currentWhiteNotWon, whiteResponses⟩
    apply WinningStrategy.await whiteTurn currentWhiteNotWon
    intro whitePoint whiteLegal
    obtain ⟨afterWhiteNotWon, continuation⟩ := whiteResponses whitePoint whiteLegal
    have blackTurn : (state.play whitePoint).toMove = .black := by
      simp [GameState.play, whiteTurn]
    rcases continuation with coveredAfterWhite | immediate
    · rcases blackCovered_response blackTurn coveredAfterWhite with alreadyWon | blackResponse
      · exact WinningStrategy.won alreadyWon
      · obtain ⟨blackPoint, blackLegal, blackWins | nextState⟩ := blackResponse
        · exact WinningStrategy.move blackTurn afterWhiteNotWon blackPoint blackLegal
            (WinningStrategy.won blackWins)
        · rcases nextState with ⟨nextMember, progress⟩
          apply WinningStrategy.move blackTurn afterWhiteNotWon blackPoint blackLegal
          have nextWhiteTurn :
              ((state.play whitePoint).play blackPoint).toMove = .white := by
            simp [GameState.play, whiteTurn]
          apply winningStrategy_of_member closure nextWhiteTurn nextMember
    · obtain ⟨blackPoint, blackLegal, blackWins⟩ := immediate
      exact WinningStrategy.move blackTurn afterWhiteNotWon blackPoint blackLegal
        (WinningStrategy.won blackWins)
termination_by 6 - stoneCount (modelOf state).black
decreasing_by
  have blackUnchanged :
      (modelOf (state.play whitePoint)).black = (modelOf state).black := by
    simp [modelOf, GameState.play, whiteTurn]
  rw [progress, blackUnchanged]
  omega

end ConnectPlay.FourInRowSoundness
