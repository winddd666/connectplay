# Five free cells also cover a second decoy

In pure blocking, from any position with Black to move and a matching M of
empty cells, suppose every activated (Black but no White) k-window contains
a pair. Each unpaired cold (all-empty) k-window must contain at least five
**initially free** cells, i.e. cells not used even by pairs extending
outside the window. Then White can prevent a Black k through Black's next
**k+2 moves**, for k ≥ 5. In particular k=7 gives nine moves. This improves
the one-decoy guarantee; no sharpness at k+2 is asserted.

The argument only uses ordered lines with distinct lines meeting in at
most one point, and each window a contiguous interval on one line.
There is no physical radius restriction. The matching may be chosen at
this turn; this does not prove the hypotheses can be renewed later.

## Work only in the order of the free cells

Whenever Black hits an intact pair, take the mate. If a pair was already
blocked, or on any turn not used below, any legal discretionary reply
suffices. We describe White's strategy on the subsequence of Black moves
on the **initially** free sites. Each such move permits a discretionary
response. On every line discard all sites not initially free, including
old stones. Split the resulting order at White stones. Ignore segments
of fewer than five sites. Extra White stones can only split or shorten
segments; a black point at a segment end remains at that end in any
surviving subsegment containing it.

A possible winning window would have to be initially unpaired and cold.
Its free cells form a contiguous interval within one surviving segment.
It must get at least five free Black moves; at most two Black moves
(including free ones) can be made outside the window.

## Service

For two or three specified free Black moves in the same surviving segment
of a line, a service takes a gap between them if there is one. Otherwise
close one side of their consecutive run at the immediate neighbor in the
free order. Here the specified points are the only Black points in their
segment when served. If the segment has already been split, if the run
already touches an end, or if no such line exists, the corresponding
service may be vacuous. A serviced pair that remains together without
further Black additions is consecutive at a segment end.

After each of free Black moves 1–4 and its response, keep every surviving
segment at ≤2 Black or **three consecutive Black at an end**. If the
new move brings a segment to three, serve the triple. If it brings a
segment to four, the old three were consecutive at an end. Close just
beyond the four if consecutive, or immediately beyond the old three
if separated; the short piece drops out. Two segments with ≥3 cannot
coexist yet: distinct lines would already require five points.

When there is no triple of collinear moves among the free Black moves
so far, use the following spare schedule:

* At move 2 serve the first pair.
* At move 3 serve the pair 1,3.
* At move 4 serve the pair 2,3.

Here collinearity refers to the allowed physical lines; a pair not on
such a line needs no service. This ensures that **if** the first four
have no collinear triple, every pair among the first three has been
served. No future information is necessary.

## The fifth and sixth free moves

At move 5, if one segment reaches four, repair it as before. No other
segment can have three since 4+3−1=6. A single new triple is handled
as before. An old triple not enlarged remains safe. The only issue is
**two new triples** on different lines. They use all five points with
the fifth at the intersection. Their two old pairs partition the first
four, which have no collinear triple: each of the two lines contains
just its own pair among those four. One pair uses only the first three,
so was served. Since it still lies together, one of its members is at
a segment end. Serve the *other* triple now. Thus after move 5 no surviving
segment has more than three Black, and any with three has a Black point
at an end (the three need not be consecutive). A pre-existing triple
not through the fifth cannot coexist with another triple on a different
line unless the new triple uses one point of the old one. In that case
only the new triple needs service.

At move 6 at most one surviving segment can have four Black, since
4+4−1=7. It has Black at an end by the preceding invariant. From that
end take the first vacant site. One piece is a run of at most four and
is discarded; the other has at most three. The first five moves never
made five even before White responded, and neither could the sixth.
After the sixth response every surviving segment contains at most three
of the first six free Black moves. But a win by move k+2 would need at
least four of those six in its window. If six free Black moves are never
played, the earlier invariant already suffices. This proves the claim.
