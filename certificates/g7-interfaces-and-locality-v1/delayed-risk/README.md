# A single fork defeats adaptive two-ply ES scoring

Run `python3 -B verify.py` (standard library). This is a **counterexample
to a policy family**, not to White non-loss. The board is the empty
20×20 square, with all 952 real seven-windows and alternating single
placements. Black tries to complete a window; White only blocks.

## Mechanism

The policy compares the amount of pressure paid off **now** with the
worst pressure **after Black's next move**. Both numbers choose the
same wrong move. On White's 20th turn, site 167 touches thirteen weak
windows, with three containing one Black, five containing two and five
containing three. Their raw ES weight is 3·2+5·4+5·8=66. Site 85 lies in
just two living windows, each containing five Black. Its weight is only
2·32=64, but the two threats have different outer endpoints.

Choosing 167 eliminates 66 and leaves maximum next gain 64. Choosing 85
eliminates 64 and leaves maximum next gain 66. Black therefore gets 85
on move 21, completing the six sites 25,45,65,85,105,125. Whatever White
does, Black wins the blocking game at 5 or 145 on move 22. No earlier
Black move opens a one-empty window: an immediate forced-block override
cannot change the witness. A two-empty fork check can; this is exactly
the structural information missing from both scalar scores.

## Quantifiers and exact replay

Use cell index x+20y, 0<=x,y<20. The verifier gives all 41 placements up
to the fork, alternating Black and White. At each White turn, let F be the
sum of a^b over all windows not hit by White, where b is the number of
Black stones in the window and a>1. At a=2 this is the usual ES sum
multiplied by 128. Windows are counted separately, not deduplicated by
their residual empty sets.

Write P(x) for the portion deleted by White at x and

    M(x) = max over legal y != x of sum_{living e: y in e, x not in e} a^b(e).

The two quantities to **minimize** are F-P(x) and
F-P(x)+(a-1)M(x), respectively after White now and after the worst
single Black reply. This is a one-White/one-Black horizon, not deeper
minimax.

* At a=2, on each of the 20 turns the recorded White move uniquely
  maximizes P and simultaneously minimizes M. Consequently even an
  arbitrary history-dependent finite coefficient lambda>=0 in
  `maximize P(x)-lambda*M(x)` is forced to choose it. The same holds for
  minimizing M with maximal P as tie-break, not for arbitrary M-only ties.
* More strongly the same White move **strictly minimizes both total
  potentials**, each for every real a in [1.96,2.02]. The policy may
  change a at every move, use different a for the two objectives, or
  switch and mix them arbitrarily with nonnegative, not-all-zero
  weights. Every reply is still forced. There is no assumption that
  the policy commits to a fixed schedule at the start.

For the continuous statement, P and M are nonnegative and nondecreasing
in a. For a candidate c against each other legal x and a in [l,h],
it suffices to check

    P_l(c) > P_h(x),
    P_l(c) − P_h(x) + (l−1) M_l(x) > (h−1) M_h(c).

The verifier bisects until these strict integer-scaled bounds hold,
with a total of 117 closed subinterval checks over the 20 replies.
No floating-point estimate or sampling enters the proof.
