# Radius one: White can prevent a seven through Black move 10

On the empty integer plane let Black play first, and let every White
reply be within Chebyshev distance one of the last Black move or a pass.
White can keep Black from making **any true seven through Black move 10**.
Together with the independent attack in `radius-one-eleven`, this pins
the **earliest worst-case Black win at exactly 11 Black moves** (21 plies
counting passes). It applies both to pure blocking and if White's own seven
ends play in White's favor. This is a restriction on White's replies, not
on their knowledge. It says nothing about unrestricted play.

Run `python3 -B check.py` with assertions on. This is a finite opening
calculation plus a one-dimensional proof. The checker needs no file,
third-party package, supplied search ordering or previous result.

## 1. What can demand a reply?

On a line call a true seven **acute** if it contains no White and no
two adjacent empty points. With at most four Black stones on the line,
absence of acute windows is equivalent to being able to cover all
White-free sevens by disjoint pairs of adjacent empty points.

Here is the proof of sufficiency. In each interval between White stones
(including unbounded intervals) mark every possible start of an adjacent
empty pair. Every six consecutive start positions inside the domain have
a mark: otherwise the corresponding seven is acute. We want a subset
of marks at distances from 2 through 6, still hitting every six consecutive
positions. At a finite end use a virtual mark one step outside the start
domain; its distance to the next selected point need only be at most 6.
Ignore intervals shorter than seven.

At most eight potential starts are missing, two per Black stone. Hence at
most one gap between consecutive marks, including virtual marks, has length
6: each such gap consumes five missing starts. In each run of consecutive
real marks retain both ends and fill between them in steps 2 or 3; this
works for any run except length 2. Keep singleton marks; on an unbounded
run use steps 2 from its end, or either parity if doubly infinite. For
runs of length 2 keep the right mark to the left of the exceptional gap,
the left mark to its right. If there is no such gap choose the same side
everywhere. The exceptional gap does not increase; any other between-run
gap increases by at most one. This proves the claim.

Maintain such a matching independently on each line that is still
**live**, recomputing through its fourth Black stone. Incidental White
stones only help. From the fifth stone on, keep the last matching: when
Black takes a paired cell, take its mate unless already White. Matching
is within a line, not across lines.

* A live line through the new Black point p requests service if it now
  has at least five Black stones, or, for smaller counts, an acute window.
* Select a requesting line of largest Black count. In a tie at four
  prefer one with an acute window containing all four. Retire any other
  requesting lines; never count on them again.
* Service via the prior matching. If no actual payment is needed the
  response is free. For counts through four any payment hitting **all**
  new acute windows on the selected line works: the matching can be
  recomputed. The old matching guarantees a common legal payment if
  needed: each acute window must just have lost its pair at p.
  With three stones the only acute pattern is `.B.B.B.`, so either
  adjacent point on that line suffices.

Adding White cannot make a new White-free window. An intact matching
also forbids completion on the very move when the line is retired.
The opening rule below uses free responses and permitted tie choices;
elsewhere any choices conforming to these rules suffice.

## 2. The only dangerous prefixes

Suppose Black wins by move 10. At retirement of the winning line L,
write p for the current Black point and M for the line served instead.
They share only p. M then has at most four Black stones because its
other stones lie outside the eventual seven. By the priority rule L
also has at most four. Both therefore have acute windows through p,
before White replies.

If L has four, so does M. All four L stones must be on the eventual
seven: the other three on M already use the entire outside budget.
Thus L has an acute window containing all four. Indeed, if the chosen
acute window has only three, they are at offsets 1,3,5. Since the
fourth is outside that window but has to fit with those three in some
seven, it is at offset −1 or 7. Shift one step to include it: the
new seven is still White-free and acute. By priority M then also has
a full four-stone acute window.

If L has three, M can have either three or four. Taking one acute
window per line gives the following exhaustive possibilities for the
Black stones **before** p:

* two four-stone acute windows, hence 3+3 previous stones;
* a four and a three, hence 3+2;
* two threes, hence 2+2 and at most **one** extra point anywhere.
  This includes M having four stones but only three in its acute window.
  If the extra point is in a chosen window, count it there instead.

The two windows must be untouched by White. In any such prefix of at
most six Black moves, **every line has at most three Black stones**:
a side line takes at most one from each arm and at most one extra.
Thus the only mandatory services along these prefixes are the three-stone
alerts in §1. Their direction order can be fixed arbitrarily. A prior
retirement cannot hide such a service: a line only requests from its
third stone. This is why no assumptions on later tie choices are needed.

## 3. Shielding the opening

The program temporarily puts the *future* p at zero to generate templates.
For each of four directions, take all actual sevens through p and all
three- or four-stone subsets including p with no adjacent holes. There
are 3 or 40 choices respectively. Combine two different directions, remove
p from the required stones, and translate **each** possible first required
stone to the origin. No rotations are used to discard openings. A record
stores the remaining required points, the union of the two windows and
whether one extra move (the spectator) is still allowed.

White answers the first Black move to the east. For a second Black move
q within distance 16, try all 1,087 legal placements. The first two
may both be required, or either one alone the spectator. In the latter
case the record is a translated two-threes template with no further
spectator. Discard every record already hit by White.

Thereafter play the following finite game on the surviving records:

1. At a Black move try every possible required point. An eligible spectator
   case is also carried forward if this point is outside that record's
   two windows. Include the additional spectator choices described below.
2. For White, obey any three-stone alert (first direction in the code),
   otherwise try legal adjacent moves. A full neighborhood can pass.
   Remove every record whose windows are hit. If any surviving record
   has no required point left, this line of defense fails.
3. A White move succeeds only if **all** relevant next Black choices
   are defended. Ranking replies by the number of records hit is just
   a heuristic; the checker backtracks. A successful choice and its
   subpolicy depend only on what has happened, not on the future pair
   of lines. When no record survives, revert to ordinary scheduling.

The check is over ordered histories, not independent solutions for
different windows. In particular one prefix has just one chosen White
reply, even if it is shared by many possible future intersections.

## 4. Why arbitrary distant Black moves are covered

A two-threes template has four required points of diameter at most 8.
All other required sets have diameter at most 12. If the first two
Black points are more than 16 apart, only the two-threes case with one
spectator is possible. Reply east to both. A third point in a dangerous
prefix must be within 8 of exactly one of these points. Use the checked
opening for that point as the first Black stone and the new move as the
second. The spectator is more than 8 from every required point and
cannot interfere. If neither point fits, there is no such prefix.

After two initial moves, the program includes, in addition to all
required moves, every point displaced by 1, 2 or 4 in any playing
direction from **any** required point, past or future, of a record with
a spectator available. A move outside this list could only be a spectator.
It cannot enter an acute three-stone pattern with any required point
(the spacings would be 2 or 4), or be a neighbor of any required point.
It can be erased: pass and continue the shield on the shorter history.
If the play is still a dangerous prefix this can happen only once.
The erased stone changes neither the applicable three-stone alerts nor
the legality of the subsequent shield replies. There cannot be a
fourth Black on a line in such a prefix. Outside these prefixes always
honor ordinary scheduling; if its requirements conflict with the shield,
use ordinary scheduling. A first such conflict on a dangerous prefix is
excluded by the bounds just proved.

Hence the checked shield prevents the necessary opening for a winning
retirement. No finite board boundary or hidden locality of observation
has been imposed.
