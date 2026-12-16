# Where the free-cell reserve can start from the empty board

Pure blocking, true length-seven windows in all four directions. Black
opens at O; White may answer **anywhere**. Then fit a matching M of
empty sites, with all endpoints within Chebyshev distance R of O. The
matching is selected **after** the opening; R is not a response radius
and need not bound the distance between two mates.

An activated window (has Black, no White) must contain a pair. The
*reserve* is the largest f ≤ 7 for which every unpaired cold (all-empty)
window has ≥f cells outside **all** pairs, including pairs reaching
outside it. The following are exact maxima over White and M.

| board / opening | R=2 | R=3 | R=4 | R=5 |
|---|---:|---:|---:|---:|
| plane, or either central coordinate per axis on 20×20 | 4 | 5 | 5 | 5 |
| infinite straight strip W≥10, distance 0,1,2 from side | — | 5 | 6 | 6 |
| same, distance ≥3 from both sides | — | 5 | 5 | — |

Dashes make no claim. Only windows contained in the strip count for
the strip rows. This is a capacity of the *opening certificate* rather
than a bound on the strength of unrestricted White play. The separate
horizon proofs give nine more Black moves at f=5 and twelve at f=6;
the table is not by itself a perpetual defense.

## Sliding eight pairs to avoid transverse triples

Translate O to (0,0). For the direct constructions orient x toward
the farther side in a strip. The plane star uses two pairs on each
of the four axes through O, specified by signed distances along their
primitive step:

    horizontal, vertical    (−3,−1), (1,3)
    rising diagonal         (−2,−1), (1,2)
    falling diagonal        (−3,−2), (2,3)

Every seven through O contains a pair. An unpaired seven on a main
axis contains at most two endpoints (three of the four would include
a pair). Off the axes a horizontal or vertical line cannot have three
endpoints: the two diagonal offsets both occur at absolute coordinate
2 only, while the axial offsets are odd. An off-axis diagonal meeting
both axial and opposite diagonal endpoints would require an even
axial offset. Thus five free cells suffice without spending White on
any screen; answer at (2,0), for example. If a strip cuts the star,
drop every noninternal pair. An in-board window never relied on a
dropped pair, and its free count can only increase.

At R=2 use (−2,−1),(1,2) on all four axes for reserve four. To see
why five cannot be reached at a central opening, any axis not through
White needs exactly those two pairs to protect the two one-sided
windows from O. Ignore one axis, choosing it through White when possible.
The three others force a transverse collinear triple. If the omitted
axis is horizontal, the rows y=±1 have such triples; if it is the
rising diagonal, the parallel lines y−x=±2 do. Rotation/reflection
covers the remaining cases. For the rows take the seven x=−1,…,5. Its radius-two
part contains the three forced endpoints and only one other site.
On y−x=2 the seven x=−2,…,4 has only the three forced endpoints
inside radius two; reflect through O for y−x=−2. At least one of the two parallel lines misses
White. Its chosen window has no room for an internal pair and has
at most four free sites. The same windows fit the central 20×20 case.

## An edge payment doing two jobs

When the side is at x=−d, d=0,1,2, play White at **(4,0)**. Use just
four pairs:

    (0,−4)—(0,−3)   (0,1)—(0,2)
    (1,−1)—(2,−2)   (3,3)—(4,4)

The sideways move seals all horizontal windows through O, and it also
seals every rising-diagonal window through the two unrelated endpoints
(0,−4),(2,−2). This is the only remaining unpaired two-endpoint
conflict in the half-plane x≥−2. In both cases the start x is −2,
−1 or 0. At x=−3, the next window could end at x=3, missing White.
The other three directions through O are paired. This mechanism is
not just failure of one design in the interior: the search below
rules out **all** radius-four reserve-six designs there.

Reserve seven is impossible for any finite matching on the infinite
strip. Some nonvertical window through O misses White, so a required
pair has endpoints in two columns. In a column without White, start
an upward seven at the highest endpoint. That window cannot be paired,
yet is either activated or cold with at most six free sites.

## Why the search is exhaustive

Run `python3 -B check.py` (standard library). To test reserve six,
each physical seven through O or with at least two matching endpoints
must be White-hit or contain a complete pair. Restrict to any finite
subboard: removing pairs not wholly inside cannot destroy a certificate.
A White outside is represented by a sentinel meeting no window.

The search keeps a single set of still-possible White positions,
not one independent exception per window. For each required window
branch on (a) White in it, or (b) White outside it and **every** pair
of remaining candidate sites in it. Newly marked endpoints immediately
create new requirements. Only internal pairs just selected or windows
known to be screened may be removed. With fewer than two candidates
a required window must be screened. Another valid deletion: if a
window without a pair has exactly one old endpoint, one remaining
candidate and no possible White, that candidate cannot be used as an
endpoint. It would create an unprotectable two-endpoint window.
The search does not cap auxiliary pairs or demand that they touch
the activated lines.

Reflect y to put White in y≥0. For strips use a 10×19 patch with
y=−9,…,9, and O at left distance a. The five exhaustive cases
(a,R)=(0,3),(1,3),(2,3),(3,4),(4,4) visit 88,88,93,6712,79903
nodes respectively; none succeeds. Every W≥10 strip opening contains
the corresponding patch: reflect x toward the farther side, take
a=d for d≤3, otherwise take a=4. For the centered plane or 20×20
use [−9,9]², with White in x≥y≥0 by symmetry, R=5. All 18777
nodes reject. Restrictions to smaller R follow by inclusion.

## Independent arrivals

These constructions may be generated as play arrives, without an
initial tiling. If successive Black sites are pairwise Chebyshev
distance at least 13, use the star at each new arrival (or use the
edge rule at all arrivals within two columns of a side, at mutual
distances ≥15). For two radius-R neighborhoods at separation ≥2R+7,
no physical seven meets both. Thus the matching and the reserve
hold simultaneously after every completed round in this sparse
prefix. One can switch to the finite-horizon rule from the last
completed prefix when Black first attacks closer. This is a sufficient
separation condition only, not a claim that Black must stay sparse.
