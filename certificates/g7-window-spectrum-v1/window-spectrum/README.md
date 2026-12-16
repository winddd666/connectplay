# Exactly which counts are possible after n rounds?

Keep the **fixed** empty-board rule of [two-for-one](../two-for-one/README.md).
It preserves the original 232/240 classes in the pure blocking game.
All counts here refer to **individual physical windows** in the eight
other classes, not to densities, simultaneous Black wins, or new classes.

For every n-round prefix, let H count these windows containing a White
stone, S count those permanently safe from arbitrary continuation, and
D count those safe from direct completion (Black only uses remaining
sites of that window). These are targetwise tests; continue through
unrelated lines when testing a target. Then

**ceil(n/8) ≤ H ≤ S ≤ D ≤ 2n.**

Moreover every integer m in [ceil(n/8),2n] is realized with **S = D = m**
on some legal prefix. The upper end needs cooperative Black choices;
the lower guarantee holds however Black plays. It does not assure that
a *particular* additional window is safe. The 2n side uses the companion's
direct-order bound; the n/8 side below is new and uses the fixed response,
not the wider choices in that bound.

Run `python3 -B check.py`. It verifies the companion checker hash,
replays its proof and checks this extension. No outside dependencies.

## Six-station columns

Keep the companion's **normalized** letters, F=(1,−1) in station
coordinates. Fix ε in {0,1} and k integral. At integer t put

    X = (ε,0) + k(6,−6) + t(1,1)
    R, Z, L, X, Y, U = X + jF,  j = −3,−2,−1,0,1,2.

All these columns partition the stations: the phase mod 12 uniquely
gives ε and j; the remaining expression in k,t is unique.

Only two facts about each prefix are needed.

1. A station with Black has White on W or N. WN and each axis are
   hit or still have at least two vacancies.
2. Across consecutive stations inside a column, the ordinary target
   consists of physical NE on the first and physical WS on the second.
   If either contact is all Black, the other contains White. Otherwise
   the other would need two vacancies (or Black could finish this
   protected target). But the full contact has sent at least once,
   always looking first into that other contact. It could not have
   remained empty. We do not constrain the outside neighbors.

At the cut just before t read the following bits. Any White on one
of the indicated sites sets that bit. In the entries, R.W means
normalized W in R. Start stations denote actual omitted windows, with
the companion's *physical* E for SE starts and N for NE starts.

| bit | right of t−1 | left of t | window start | charge |
|---:|---|---|---|---:|
| 0 | L.WS, X.W | R.W, Z.NE | SE at R_t | 8 |
| 1 | X.NE, Y.W | Z.W, L.NE | SE at Z_t | 8 |
| 2 | Y.NE, U.W | L.W, X.WS | SE at L_t | 8 |
| 3 | R.SE | R.N | NE at R_t−(4,2) | 4 |
| 4 | U.N | U.SE | NE at U_(t−1) | 4 |

Each SE entry uses six of the seven sites; each NE entry uses three.
The centers are not needed. Each of the first three starts separately
runs bijectively through one SE phase as k,t vary; the last two each
run through the same NE phase. The two ε values give disjoint phases.
Thus **at most 8H** is charged, without assuming distinct windows
have disjoint supports.

## A 32-state potential

Let l,r be the left and right masks of one column, p the preceding
right mask, and c(p | l) the above charges on the bitwise union.
For the explicit 32 numbers P in the checker, every allowed column has

    number of Black stones ≤ c(p | l) + P[p] − P[r].

The checker enumerates all three-colorings of one cross allowed by
fact 1. While extending a column it keeps just the contact status at
the open end (hit, all Black, or neither), the two masks and the
maximum Black count. Fact 2 is tested at each join; outside neighbors
are freely allowed. After six stations the 1,536 summaries give 49,152
comparisons, 120 tight. Summing along each t-line from empty columns
to empty columns cancels the potential. Only finitely many columns
are occupied. Hence n ≤ 8H.

## Why every integer is possible

Consider the SE window starting at (17,8). In the following four
stations, in this order, play the indicated **normalized** Black moves:

| station | Black | White |
|---|---|---|
| (8,0) | N C | W S |
| (9,−3) | W C | N E |
| (9,−1) | W C | N E |
| (10,−4) | N C | W S |

The checker replays every nonempty prefix. There is exactly one
physical omission with any companion direct-order mark, namely this
window, which already has White. All untouched stations have no marks.
Therefore each length 1 through 8 yields H = S = D = 1. The legal
prefix has no real seven for either color.

For m ≤ n partition n into m lengths from 1 to 8 and use distant
period translates of those prefixes. For n < m ≤ 2n combine m−n
single two-for-one activations and 2n−m length-one examples above.
Use sufficiently separated copies, for instance translations by
distinct multiples of 100(1,3). Each copy receives its unchanged
replies. The maximum-side examples guarantee two omissions each;
a length-one two-for-one activation also has at most two distinct
marked omissions by the companion ledger. Station marks are local
and no station is shared, so no further direct-safe windows appear.
All constructions are finite. The empty case has zero counts.
