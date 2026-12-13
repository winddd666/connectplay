# Exact label transport and derived local abilities

The finite transport audit found useful new declared target abilities without
solving new local games. A label permutation is a complete bijection of all 24
cells. Transporting every original target and every legal response through
that bijection preserves local safety. Physical line scores are checked
separately and never establish game safety by themselves.

The primary artifact root is `certificates/defense-label-transport-v1/`. No
existing public defense checker or frozen oracle was modified. All six initial
release files and `releases/manifest-06.json` remain unchanged.

## Actual coordinate maps and finite enumeration

The complete physical catalog has 212 blocks and 27 distinct labelled target
universes. The audit checked their actual `locate`/`unlocate` coordinates,
complete line intersections and periods. Comparing every block pair under all
eight D4 transformations found 22,220 actual congruences but only four distinct
label permutations: identity, exchanging the two 12-cell slots, full label
reversal, and reversal within each slot. The original second slot's row
reversal is included in the coordinate checks.

The search additionally considered 1,152 explicit combinations of simultaneous
row/column permutations, slot reflections, and slot exchange. Every target
image was independently inverted. For the four sources u0-89, u2-89, u0-90 and
u0-91, this produced 4,608 distinct target families. The more complicated
permutations did not improve the old g0 58-residue-weight maxima beyond the four
actual D4 label maps. No GPU or additional server search was necessary.

| Source | Best old g0 kind 0 weight | Best old g0 kind 1 weight | Raw capacity |
| --- | ---: | ---: | ---: |
| u0-89 | 22 | 29 | 89 |
| u2-89 | 16 | 25 | 89 |
| u0-90 | 19 | 28 | 90 |
| u0-91 | 19 | 28 | 91 |

These scores broke the then-current finite-library witness maxima 17/25. They
did not constitute a global coverage improvement. Subsequent root recombination
and replacement duals correctly superseded that witness.

The full 4,608-family index is
`finite-index/transported-policy-targets.json.gz`, SHA256
`33fa5dfb82aba982048c286297af54afb1d255b1ddadc7a7f46ae16c963e6ad4`.
It preserves every exact target family, its complete permutation, source
certificate semantic identity, full proof pool and original verified release.

## Independently replayed positive releases

The six initial releases cover both g0 kinds for u0-89, u0-90 and u0-91.
Each was verified in a separate process against the complete unchanged source
proof. Total original replay states across the six checks were 1,161,410.

Their manifest SHA256 is
`00ba772c5b7db84caddbec9c76cb7970925ba72ea7cb3ddafab3ce7681915967`.
Each release contains the actual full source-replay report, complete transport
record, exact original pool and semantic hashes, permutation and physical
score. The explicit verification kind is
`full-source-replay+exact-label-bijection+physical-line-audit-v1`.
These declarations are not presented as ordinary proofs with unchanged labels.

A seventh independently verified transport answers the later 88-residue
weight witness: u0-89 with the two 12-cell slots exchanged has kind 1 score 18,
exceeding that witness's maximum 14. Its full source replay again checked
201,308 states. The release is
`g0-witness-293/u0-89-slotswap-kind1/release.json`, SHA256
`8a410ada2a24f2c61f6ba16ef7741ee00464a6ea92fb9e06667b63e4ea2aea6d`.
It uses a new directory and does not change the original six declarations.

## The old library was not closed under physical D4 label maps

For the original 280 declared policies, identity/slot exchange/full reversal/
slot reversal had respectively 0/272/224/268 target rows absent from the old
library. After removing equivalent dominated target supersets, their union
contains 712 new minimal families. This closure calculation alone was labelled
an identity audit until its source proof chains were checked.

`derived-library-v1/` subsequently streamed the original complete compressed
pools, one certificate at a time, rather than expanding the entire large
library in memory. The pools were hashed before and after scanning:

- The 163-policy pool, SHA256
  `2c72f650880925846d415e6f9637b872cb124e8c13792fc80e562e208c4cb166`.
- The 117-policy maximal strengthening pool, SHA256
  `127af9c6a1567436ece7e7259e056bc38605d6e2a147ad1911555d261d056686`.

Each complete certificate receives a semantic SHA256 and is matched to its
exact original index and targets. The old `partial30` verifier's frozen code
first replays **every one of the 163 library proofs**, then checks its 30
physical cases; the campaign's unfinished geometries do not restrict this
full-library proof replay. For strengthening, all 226 original complete replay
reports were hash checked, matched to the answer snapshot and exported source
index, and linked to the precise representative certificate in the 117 pool.

The five ordinary releases through 92 were also matched to their actual
original full-report files and complete pool semantic identities. Thus all
285 source identities passed. None remained pending. The derived 6,688 target
families all passed exact forward and inverse transport checks. This stage
does not rerun the original local-game proof search or mechanically replay
every large proof again; it preserves the existing completed full-replay chain.

The admitted library is
`derived-library-v1/admitted-run01/library.json.gz`, 565,588 bytes, SHA256
`b8643d91be57f5b890c5a6e849db79cbd02036a21c35162ab7f68870ffc1eb34`.
Its verification kind explicitly distinguishes prior full replay plus current
original-proof identity and bijection checks from a fresh ordinary replay.
Positive global constructions still need transport-aware proof assembly and
exact physical coverage verification.

For each g0 kind, equality and containment of **actual distinct real lines**
reduce these abilities to 514 retained columns. Each kind preserves all 6,174
individual removal witnesses, with the removed and retained line bitsets and
the exact additional-line set. These witnesses apply only on the fixed physical
block. They do not remove policies from other geometries or the full library.

## Small-core audit of the later 25-residue witness

The sparse 25-residue witness still touches all 24 labels of both blocks. Its
actual weighted intersections number 37 and 36, not 25, because separate real
starts with the same periodic residue must keep their multiplicity.

Both blocks admit ordinary complete static pairings with score 12. Each proof
has twelve two-cell components and 36 states checked by the existing complete
defense verifier. Overlap, missing cells, missing replies and an unprotected
target were all rejected. Bounding-box, point-anchored and interval line
enumeration agree. In this particular witness every possible pair is contained
in at most one weighted actual line, so 12 is also the exact static-pairing
optimum. No optimum for arbitrary dynamic strategies is asserted.

The audit and two ordinary releases are in
`g0-weighted25-pairing-control/`; audit SHA256 is
`ea74196b8c3a421d257128aae17c8a9d21d8b70257052d0b2ac6faa138f27be6`.
The root's general static-pairing pricing line and the independently checked
extended LP were initiated from this finding. The LP results are documented in
`DEFENSE_STATIC_PAIRING_LP_V1.md`.

## Tests and preserved source versions

The transport tests include all 32,768 four-cell target families under three
permutations, random six/eight-cell controls, neutral and high-bit labels,
actual D4 geometry, incorrect-source and omitted-response attacks, physical
line multiplicity and CLI provenance tampering. Nine transport tests passed.
The streaming/containment tests add all small read-boundary/resume checks,
truncated/malformed inputs, exact set containment versus equal counts, random
direct-set comparisons and replay-identity tampering. The combined run has
33 passing tests in `pytest-combined04.log`.

`source-tested-v1/` preserves the exact source used by the six initial full
transport reports. `source-three-policy-search-v2/` preserves the earlier
three-source search implementation. `source-phase2-tested-v1/` preserves the
exact pre-formatting implementations referenced by later score, admission and
static-pairing controls. All already published result bytes were left intact.

One scanner-version edge case is explicitly recorded in
`derived-library-v1/identity-chunk02-source-version-note.json`: two unused
metadata helpers were added to the working module during the second identity
chunk. The running scanner's body was unchanged, but its end-of-run source hash
alone did not identify its already loaded module. The exact earlier source,
matching the first chunk's SHA256, was reconstructed and preserved; all later
chunks ran that frozen source tree. No original proof, extracted certificate
identity or claimed game result was changed. The version note is retained
rather than rewriting the old result.

All source pools, prior reports, unsuccessful finite attempts and completed
proofs remain available. No files were deleted.
