# Incremental forcing screens: full-library closure scope

This note corrects the interpretation of SAT results produced by
`run_four_batch_forcing_incremental_case.py` and checked by
`audit_four_batch_forcing_incremental_screen.py`. It applies to the paired,
triple, and four-domain jobs that separate the 518-type library while carrying
the 267-type library as `prior_types`.

## What the common runner proves

For paired and triple cases, the reconstructed solver contains the finite set
of old-267 clauses stored in the earlier baseline proof. The runner validates
that the baseline model avoided all 267 types, then calls `refine` with only
`job["types"]`, the 518-type library. If refinement changes the model, neither
the runner nor the common auditor rescans that final model against
`job["prior_types"]`. A reported incremental SAT result therefore proves
satisfaction of the finite stored old clauses and closure under the 518 new
types. It does not prove closure under every old-267 plus new-518 embedding.

For four-domain cases, the reconstructed solver contains coverage, pair-fork,
and stored exact-local-game-core clauses. It does not add the old-267 library;
refinement and the final SAT audit scan only the 518-type library. A four-domain
incremental SAT result therefore proves survival of that finite base relaxation
and closure under the 518 types. It does not prove old-267 plus new-518 union
closure.

The common auditor still cold-rebuilds each solver, validates every stored
incidence clause, and checks the complete final assignment against the replayed
solver and all 518 new types. Those checks remain useful. Its old boundary text
must be read with the narrower scope above because the SAT branch iterates only
over `job["types"]`.

## Consequences for existing and running jobs

Every incremental UNSAT result remains valid under adding the omitted old-267
constraints: UNSAT is monotone when additional sound clauses are asserted.
Consequently the ongoing r9/r10 work does not need to stop, and its UNSAT rows
remain high-value structural exclusions. This statement assumes the separately
audited forcing libraries and the reconstructed baseline constraints used by
the run.

Every SAT row from this common flow is a survivor under the finite constraints
actually replayed. It must not be described as a full-library survivor or as a
267+518 closure witness until its final model is rescanned against all prior
types. A prior-type hit requires fresh-model iterative refinement over the full
union, because excluding one stale witness can expose another witness.

For any future strengthening library, the safe protocol is:

1. Build one ordered, hash-bound union of all applicable prior and new types.
2. On every fresh SAT model, scan that whole union and add all embeddings of the
   selected violated type.
3. Continue until the solver is UNSAT or the final model has no embedding from
   any union member.
4. Independently rebuild the geometry, all source clauses, every learned
   embedding, and the final UNSAT verdict or union-free SAT assignment.

The paired old-267/new-404 corrected run is the first local use of this protocol.
Its immutable results live under
`certificates/defense-paired-safe-transport-v1/combined-old267-new404-full-union-v2/`.

