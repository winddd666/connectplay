# An online normal form: one forced physical handoff per tree edge at most

A long nested seam may need several virtual points, yet any winning
defense can be run with **at most one useful real handoff per edge**
simultaneously, no long jumps and no speculative cross-payments. Every
handoff can be made on a window containing the current Black move.

## Setting

Pure blocking, empty board, Black first, White passes allowed. A finite
or countable forest has disjoint stations at its vertices. A forbidden
Black set is either internal to a station or a union of two nonempty
arms at adjacent stations. On each edge the arms at each end are nested
by inclusion. The endpoint orders need not agree. Different edges may
share real points within a station. All targets are finite.

This result is conditional on physical White safety. It imposes no
preset local ownership of crossing windows. It counts physical replies,
not all history information or the fillers needed to play out a finite
board without passes. It is not an assertion for general spatial cycles.

## Transforming an arbitrary defense

At a stable position discard White-hit goals and delete Black points
from the others. If an arm becomes empty, its other arm is now an
internal hard duty; perform this cleanup **before** the next Black move.
Disconnect any edge with no remaining two-sided duties. Keep a winning
continuation per component; outside moves and replies can be treated
as passes when restricting to a disjoint component.

After Black at v, a winning continuation may choose a reply at v or
pass. Keep such a choice. For a reply at some other vertex in the
component, take the **first** edge e on that path and split the tree
into L containing v and R on the far side. Temporarily omit the
two-sided duties of e, keeping all previously absorbed internal ones.

* L is White **after** Black, with Black to move again. Take the original
  continuation after its external reply and restrict to L. The reply
  on the R side did not occupy anything in L.
* R was White **before** Black, by restricting the pre-move continuation.

White could therefore take any point in the smallest residual R arm
of e. It is still free, since Black moved in L. This point kills every
crossing on e. Play each side independently, granting R this extra
White point. The prescribed point is at the adjacent vertex, regardless
of how far away the original reply was.

There is a sharper choice. Let R+ also require the R arms whose L arms
were just filled by Black.

* If R+ is White, take a point in the smallest **still nonempty** L arm
  of e, or pass if none remain. This is a local reply at v. It disposes
  of the remaining two-sided duties; play L and R+ independently.
* Otherwise **every** successful reply must enter R: if not, Black can
  play just the winning R+ attack. Use the R-side payment above.

Thus a real crossing only happens on a newly completed L arm. Both the
Black stone and the payment lie in the same target. For a literal seven
this bounds their Chebyshev distance by six. At most one incident
subtree can have such an emergency, since distinct incident subtrees
are disjoint. Each actual handoff removes its edge permanently. Applying
the rule at each turn establishes all bounds simultaneously, also on a
countable tree with a given winning continuation. Infinite existence
does not by itself give an effective test of R+.

For clarity, on a countable board lack of White safety already gives
some finite losing family. Otherwise take defenses for increasing finite
families. Index replies by finite Black words and extract a diagonal
subsequence whose reply at each word is eventually fixed or escapes
every finite set. Treat escape and unavailable moves as passes. Any
finite violation in the limit would also occur in a large finite game:
the previous White replies agree on membership in the finite set of
Black cells of that word. This is impossible. Ordinary finite backward
induction therefore provides the attacks used here.

For a direct conversion not using an R+ solver, stay local when there
is no newly completed L arm and pay across whenever there is one, at
a proposed nonlocal reply. This still gives the same one-crossing,
adjacency and distance bounds, but the handoff may not be necessary.

The shared-point property is needed **on residual arms**. A common
point in the initial arms alone does not justify this proof once Black
has taken that point. Nonempty residual nested arms have a smallest
member (the arms are finite), which is sufficient.

## Exact zero versus one on a specified edge

Split at the selected edge. For each crossing U union V test whether
the L board, including everything on that side, can additionally guard U
as a hard duty, and similarly for V on the R board.

If every crossing has at least one such hard end, assign it there.
Each side only has to guard the smallest of its assigned arms. These
two independent defenses avoid the edge altogether.

Otherwise pick a crossing with neither end hard. Black can force a
handoff in **either specified direction**, in separate plays. For L to
R, attack L with U added as a hard target. Until U is full, White
cannot spend a reply outside L. Otherwise the internal L game after
Black alone would have to be safe; White could instead have taken a
remaining U point, deleting the extra duty while preserving internal
safety, contrary to the winning attack. In a globally safe play the
attack cannot end on an internal violation. On the turn completing U,
White must enter the still untouched R or the R attack with V added
wins. On a finite L of n points this takes at most ceil(n/2) Black
moves, since even a pass before that last move would lose in L.
Exchange sides for the other direction.

These are per-edge lower bounds; no claim that every individually
forceable edge can be forced on one history. A transfer between
non-neighbors counts as crossing each separating edge for the lower
bound. The normal form itself never needs such a jump.

## Real examples

* The distance bound is sharp. Put a horizontal seven at x=0..6 and
  pair each inner point x=1..5 with a private mate immediately above
  as a hard duty. Split between 3 and 4. Pairing the endpoints as well
  suffices. Black first charges the five inner points, forcing their
  mates, then plays 0; only 6 works. This does not bound local replies.
* For a larger example use local IDs 0..6 at x=3-i on the left,
  x=6+i on the right, all at y=0. Put private vertical hard pairs
  at x=4,5 as above, one per side. Keep all four horizontal sevens
  starting at 0..3. Require these additional collinear internal sets:

      left    034  235  36  146  0156
      right   24   1235  0345  0356

  White can pair the pads; Black can charge them first. On the core,
  U and V are prefixes of lengths i and 5-i. Direct physical minimax
  finds White. Only i=4 has neither end hard. Black on the left can
  play 3,0,2,1; the first three replies are forced to 6,4,5, and
  now only right 0 works. Conversely opening at right 0 immediately
  forces a reply into the left since 0123 cannot be made hard there.
  Thus the worst-case useful transfer count is exactly one.

Run `python3 -B check.py`. The numerical replay uses only real occupied
sets; the general theorem above is independent of any ticket theorem.
