# Exactly where local append-only packets need a reset

Pure blocking on the physical square lattice. At each Black stone install
a packet: one White response and any matching of empty sites, **all**
inside Chebyshev radius 3 of this Black move. The matching is a reserve,
not a prescription for the actual next White move. The packets need not
be congruent or periodic; they may depend on the whole history. In the
append-only model no earlier pair is changed, no new pairs are added in
older disks, and neither endpoint may lie outside the new disk.

After each White reply require:

1. Each activated seven-window (Black present, no White) contains a pair.
2. Each cold seven-window (all empty) containing no pair has at least
   five free sites. A site is free if not an endpoint of **any** pair,
   including one going outside the window.

**The exact spacing threshold for append-only play is 10.** If Black's
points are pairwise at distance at least 10, even one fixed packet works
forever. With spacing 9 no such online policy exists: against each
deterministic policy at most four Black moves suffice to lose the
reserve. This is not a win at seven-in-a-row. The counterplay may depend
on the policy's matching; it is not a single move sequence beating
unknown private choices.

A reset repairs the **whole family** of counterexamples below. Keep
every actual White stone, and change at most three pairs in at most
one old disk. This is not claimed to suffice for arbitrary spacing-nine
play. As in the separate five-free theorem, one can instead switch to
surviving the next nine unrestricted Black moves from any certified
prefix. That is a different strategy, not an automatic renewal of
the reserve.

## Why 10 suffices

Use White east of the new Black stone. On the other seven rays, pair
sites indicated by their positive offsets:

    N   W   S   SW  NW  SE  NE
    13  13  13  23  12  12  23

For example 13 means pair offsets 1 and 3. Every window through the
new stone is hit by White or contains a pair. On any other window
not so protected, count the packet's endpoints (the *load*). A direct
check of starts through the packet gives load at most two. Moreover,
in each direction the largest Chebyshev distance between starts of
a load-two window and a positive-load window is at most nine. Thus two
packets at spacing 10 cannot jointly overload any unprotected window.

No physical seven can meet three such disks. In an axial window all
centers are inside a 12-by-6 coordinate span, so at most two fit. For
a diagonal, reflect to start at (0,0) and end at (6,6). Every center
lies in [−3,9]² with |x−y| ≤ 6. Among three pairs of centers, two
separations of at least 10 must use the same coordinate, say x.
The shared center then has both others on the same side. If to its
right, both have x ≥ 7 and y ≥ 1, hence are less than 10 apart. The
left case is symmetric. This proves the all-time assertion, without
assuming a preselected tiling or a finite set of Black moves.

## Why 9 fails

An **anchor** is a Black stone with no other packet close enough to
share a window. Start with anchor A, choose one of the eight square
frames, then place B=(18,d) relative to A, |d| ≤ 2. The possible
insertion points are (9,−k), |k| ≤ 5. Each is distance nine from both.
If any insertion fails, use it and stop. Otherwise at B use the forward
direction or turn 90 degrees either way and repeat once: place the new
anchor at (18,d') in this new frame and then insert in its seam. Relative
to the insertion the adjacent anchors are (−9,k) and (9,k+d). The old
nonincident anchor is at distance at least 13 from the insertion (its
first-frame x-coordinate is separated by at least 18−5). No window can
then meet both disks. All anchors are mutually at least 16 apart.

Run `python3 -B check.py` (standard library). It regenerates the search
rather than trusting any supplied answer table:

* For an isolated anchor it enumerates 1,380 possible packets after
  dropping pairs not contained in any real seven. Such pairs can never
  help: deleting them loses no guard and increases free sites. All
  optional collinear pairs are allowed, including transverse pairs.
* In the insertion disk, call a window interior if its x coordinates
  all lie in [−5,5], in the seam frame. It cannot touch an outer disk.
  An axial window through the insertion could be helped from outside
  only at its very last cell with x = ±6, and only by White, not a
  whole pair. **Grant an unconditional pass** if either anchor's White
  touches such a window. Otherwise require all activated windows at the
  insertion to be covered locally, and enforce the five-free condition
  on interior windows. There are 1,076 retained insertion candidates.
  We do **not** require these packets to work in isolation.
* Enumeration branches on an unsatisfied window, trying every local
  pair of unoccupied cells it could contain. Adding pairs can only
  increase an unguarded load, so every valid completion must include
  a guard there. At a provisional solution we also branch on optional
  pairs. For the insertion it suffices to add guards of still-unguarded
  noninterior windows: if a full completion is still needed, some
  boundary violation must gain a pair; new interior debt is again
  handled by ordinary branching. No guard of an interior-only window
  is needed proactively. All symmetry reductions preserve these tests.
* Every remaining window at the insertion meets at most one outer disk.
  For insertion load 1 or 2 reject outer loads ≥2 or ≥1 respectively.
  At load ≥3 require an actual outer guard. Conversely, an insertion
  guard makes the load irrelevant. Therefore, for a fixed insertion
  packet the compatible left and right packet sets form a rectangle.
  Take their union over packets, including the passes, then intersect
  over the eleven insertion points. The result for each d is a relation
  on anchor pairs. The quantifier order matters: the same anchors
  must answer every insertion but the new packet can vary.
* For 340 first packets, some d leaves an empty row, so a failing
  insertion is available whatever the second packet. Allowing the
  forward or two turning frames puts 728 second packets in this class.
  For 966 first packets some d leaves only these second packets, or an
  empty row. Every first packet can be rotated/reflected into the 966.
  Thus at most four moves suffice, even with the passes.

The obstruction also fits an empty 91×91 square by starting centrally:
all possible Black centers lie within radius 36, and every window needed
is within 3+6 more. This negative result is **not** asserted on 20×20.

## Six rows repair every insertion above

Now pay White at the northeast neighbor in **global** coordinates
every time. The anchor starts in row A. At the insertion use any of
the six rows and, if needed, reset one of its two neighbors to B, C
or D. No White moves are undone. Test all choices and take a valid one
with fewest changed old pairs.

        E   N   W   S   SW  NW  SE
    A   12  12  13  13  23  12  12
    B   23  12  13  13  23  12  12
    C   12  23  13  13  23  12  12
    D   12  12  13  13  12  23  23
    E   13  23  13  12  23  12  13
    F   23  13  12  13  23  13  12

Here D flips the three diagonal pairs while B and C merely shift one
axis pair outward. The positive test uses **no passes**, and reconstructs
the physical windows directly. Across 8 frames × 5 shears × 11 offsets
the minimum changes in this menu are 0 on 140 cases, 1 on 136 and 3
on 164. The counts are oriented test cases, not 440 independent orbits.
Multiple such insertions can interleave whenever their incident anchors
are disjoint, all anchors are mutually ≥13 apart, and each insertion is
≥13 from all nonincident anchors and other insertions.

Both positive constructions restrict to the open W10/W12 straight strips
and to 20×20. Simulate on the plane; when the prescribed White neighbor
is out of bounds, play any legal adjacent substitute. Earlier stones
are too far away to interfere. Drop pairs crossing the board boundary
or hit by actual White. No live in-board window loses an internal pair;
the cold reserve cannot decrease.
