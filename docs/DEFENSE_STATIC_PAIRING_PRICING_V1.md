# Static pairing pricing

`src/connectplay/static_pairing_pricing.py` proposes a complete disjoint pairing
of an even physical block of at most 24 cells. It prices every distinct actual
winning line once when at least one selected pair lies inside that line. Different
actual starts that fold to the same periodic class retain their multiplicity.
The model uses all 276 pairs for a 24-cell block, one matching constraint per
cell, and a Boolean equivalence for each actual line's covered status.

Weights are exact integers, `Fraction` values, or `[numerator, denominator]`.
Their denominator LCM is `scale`; all objective values in `weighted_score` and
`capacity.weighted_total` use scaled integer units. `rational_weighted_score`
retains the reduced original value. Floating weights are rejected. The helper
`price_above_kind_max` requires the old maximum to be integral after scaling and
uses the strict threshold `scale * old_maximum + 1`.

```python
from connectplay.static_pairing_pricing import (
    price_above_kind_max,
    verify_static_pairing_column,
)

answer = price_above_kind_max(
    cells, period, weights, old_kind_maximum, timeout_ms=3000, maximize=True,
)
report = verify_static_pairing_column(answer)
```

`price_static_pairing(cells, period, weights, threshold, *, k=7,
timeout_ms=3000, maximize=True)` accepts the explicit threshold in original
rational units. Solver time is limited separately from model construction and
independent verification; the enclosing campaign supplies its hard process
deadline. An Optimize model, including an incumbent returned after a timeout,
is only a proposal. A disjoint partial proposal can be completed with unused
labels because adding pairs cannot remove coverage. A fixed complete baseline
is also checked. Solver failure, infeasibility or an insufficient score produces
`unknown`, with no released column and no mathematical upper bound.

A `verified_new_column` result includes `problem`, its canonical SHA, `pairing`,
`certificate`, `capacity`, both score units, and `verification`. The certificate
uses the existing ordinary `components` format: each pair has the complete
two-cell defense `[[1, 0, 1], [2, 0, 0]]`, so a 24-cell strategy has 12 components
and 36 replayed states. The independent checker requires the exact complete
matching and target family, replays this ordinary certificate, then enumerates
real winning lines inside a coordinate bounding box and recomputes their union
and score. It does not use the proposal's Boolean assignment or alleged score.
The caller additionally binds these explicit physical inputs to the selected
source geometry and original dual bytes before adding a column to a library.

The 24 tests enumerate all 3, 15 and 105 perfect matchings on the 4-, 6- and
8-cell controls. Every matching is checked against an independent point/slot
line enumeration, exact rational totals, all Maker first moves with mate
responses, and the ordinary certificate checker. Proposed small optima agree
with this exhaustive enumeration. Other controls reject overlap, unavailable
labels, altered targets or proofs, missing real lines, false scores, changed
scales, incompatible thresholds and unproved negative or optimality claims.

The two actual geometry-0 controls for dual
`8dec9746bee8ce419b515cee194fdb3db34ea95c961f1bd788d0155ba5c5a0bf`
both return score 12, above the former kind maxima 5 and 4. Each complete result
is about 20 KB and independently passes the 36-state ordinary checker. The
nonbinary control has scale 6 and also passes; an unreachable threshold remains
unknown. Artifacts and a fresh process replay with proof memoization disabled
are in `certificates/defense-static-pairing-pricing-v1/controls-v1/`.

Frozen module SHA:
`517cd446ba6f52d2e1bc472445fca3c38eae9291970d9dc1e555680a228e45d2`.
Frozen test SHA:
`727f089df42d57cf0ecd68b40a3794cf6e5721fcb0d14a91344cca23f258dbaa`.
These controls establish correctness of the released positive columns. They do
not establish that a static pairing family is closed under pricing, that any
solver output is optimal, or that the global board has improved coverage.
