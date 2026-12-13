# Static pairing as an extended LP relaxation

This is a proposed finite LP formulation, not a new computed bound. It includes
every static matching on each 24-cell block without enumerating its columns.
It may be combined with any explicitly declared safe policy library. It does
not include every possible dynamic local defense.

The immediate motivation is the g0 25-residue weight certificate
`8dec9746bee8ce419b515cee194fdb3db34ea95c961f1bd788d0155ba5c5a0bf`.
The 293 plus 6,688 finite-policy superset had kind maxima 5 and 4 for these
weights. Ordinary complete static pairings independently achieve 12 on both
kinds. Their ordinary component proofs and three independent physical line
enumerations are preserved under
`certificates/defense-label-transport-v1/g0-weighted25-pairing-control/`.
These are local weighted counterexamples to a proposed universal 5/4 bound;
they do not establish a global coverage improvement.

## A local fractional matching relaxation

Fix one actual physical block of kind `k`, with cells `V_k`. Let `L_k` be every
distinct real seven-line start intersecting this block in at least two cells.
For `l in L_k`, retain its actual intersection `I_l` and its periodic residue
`rho(l)`. Different real starts remain different variables, including when they
have the same residue. Let `q_r >= 0` be exact rational periodic weights.

For each unordered cell pair `e`, introduce `x_e >= 0`. For each real line
introduce `0 <= y_l <= 1`. The local maximization problem is

```
maximize   sum_l q[rho(l)] * y_l
subject to sum_{e containing v} x_e <= 1          for every cell v
           y_l <= sum_{e subset I_l} x_e         for every actual line l
           x_e >= 0,  0 <= y_l <= 1.
```

Every integral matching is feasible: set `x_e` to its pair indicators and set
`y_l` to the OR of contained selected pairs. In particular, two selected pairs
inside the same four-cell intersection contribute only one actual line. A
partial matching can be completed on an even board by pairing its remaining
cells, so using cell inequalities also includes all complete pairings.

The optimum `F_k(q)` is an upper bound on the weighted capacity of every static
pairing, including mixtures and label permutations not in the current library.
Fractional `x,y` do not themselves constitute a safe policy or a construction.

## A joint dual with no matching-column enumeration

Use nonnegative variables `a_l` for `y_l <= 1`, `b_l` for the line-containment
constraints, and `u_v` for the cell constraints. A feasible local upper bound is

```
D_k = sum_l a_l + sum_v u_v
a_l + b_l >= q[rho(l)]                           for every actual line l
u_a + u_b >= sum_{l containing pair {a,b}} b_l     for every unordered pair
a_l, b_l, u_v >= 0.
```

This inequality can be verified directly, without trusting an LP solver:

```
sum_l q[rho(l)] y_l
  <= sum_l a_l y_l + sum_l b_l y_l
  <= sum_l a_l + sum_e x_e * sum_{l containing e} b_l
  <= sum_l a_l + sum_v u_v * sum_{e containing v} x_e
  <= D_k.
```

Let `c[k,p,r]` be the exact number of distinct real lines with residue `r`
protected by declared policy `p` in the physical block of kind `k`. Introduce
`t_k >= 0` and add

```
t_k >= D_k
t_k >= sum_r c[k,p,r] * q_r                       for every declared policy p
0 <= q_r <= 1.
```

Minimize `N - sum_r q_r + sum_k t_k`, with `N = 4 * period_area` (192 on g0).
For every feasible rational solution this objective is a coverage upper bound
for any assignment using the union of the declared policies and all static
pairings. The local dual variables are existential witnesses chosen jointly
with `q,t`; `t_k >= D_k` is the required direction. Reversing it would invalidate
the upper bound.

For a covered global line, the pointwise inequality is

```
covered <= 1 - q_r + q_r * number_of_blocks_certifying_this_line.
```

Summing over a period counts each block's distinct true starts with their full
multiplicity. The same argument on growing rectangular windows has only the
finite-range boundary contribution. This is the existing periodic-capacity
bound with a new family of justified local upper bounds.

There are 276 unordered pairs per 24-cell block, approximately 200 actual
line variables per kind, and 24 cell variables. This is a small fixed extension
of the dual; the number of perfect matchings need not appear. Actual true-line
containment frontiers can reduce the declared-policy constraints independently
for each fixed physical kind, while all other geometries retain their policies.

## What the relaxation does and does not settle

An objective at most 176, checked exactly, excludes exceeding 11/12 for the
declared family plus **all static pairings** on this tiling. An objective above
176 may be caused by fractional matching or line-OR slack. It neither supplies
a realizable better assignment nor disproves a stronger upper bound.

Every real pair lies in at most six seven-line starts: aligned endpoints at
step distance `d` have `max(0, 7-d)` such starts, and unaligned endpoints have
none. Summing the cell constraints gives `sum_e x_e <= 12`. Consequently the
uniform-weight local relaxation is at most 72; this also follows from the
explicit dual `a=0`, `b=1`, `u_v=3`. Thus the static-pairing extension has a
substantial raw-capacity gap below the existing 89–92 local strategies even
though sparse witnesses can price some pairings much more highly.

For the specific 25-residue witness, the independently enumerated actual
intersections give maximum pair load one. Therefore every static pairing has
weighted score at most 12. The two explicit complete pairings attain that
number. This proves the static optimum for these weights, without claiming a
dynamic-strategy optimum.

If an initial extended LP is too loose, each odd subset `S` supplies the valid
inequality `sum_{e subset S} x_e <= floor(|S|/2)`. Adding nonnegative dual
variables `gamma_S` adds `floor(|S|/2)*gamma_S` to the objective and adds
`sum_{S containing e} gamma_S` to the left side of the pair constraint. Small
odd subsets can be considered later. No such tightening has been implemented
or measured in this proposal.

Before implementing, compare the root's exact pairing-pricing loop. A useful
implementation would freeze actual catalogs and declared-library hashes,
export all rational `q,a,b,u,t`, and independently check every displayed
inequality. Unknown or timed-out optimization must remain unknown. Positive
constructions still require ordinary complete proof or transport-aware replay
for every selected local policy and exact global physical coverage.
