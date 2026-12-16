# One coordinate suffices: append-only fails, bounded resets work forever

Same physical five-free reserve and radius-three packets as in README.
Impose the stronger spacing condition |y−y'| ≥ 9 for every pair of Black
stones. The x coordinates and move order are arbitrary. Even under this
condition irrevocable packets fail in at most four moves. In contrast,
White can maintain the reserve indefinitely by changing at most **two**
earlier packets per arrival, all their centers within distance 18 of the
new Black point. At most seven old pairs change. No old stone ever moves.
This is still a restricted arrival process, not full planar defense.

## Four rows, one exceptional displacement

Always play White one step northeast. Lower-case labels are local to
this note. For each ray pair the indicated offsets:

        E   N   W   S   SW  NW  SE
    a   23  12  13  13  23  12  12
    b   23  12  13  13  12  23  23
    c   23  23  13  13  12  23  23
    e   13  12  13  13  23  12  12

Sort by decreasing y. No window meets disks of nonconsecutive centers
since their vertical separation is at least 18. For two consecutive
centers let (x,−h) be the displacement from upper to lower, h ≥ 9.
For h = 9 label the lower packet by:

* x in {0,2,3,5,6,8}: a;
* x in {−8,−5,−2}: c;
* x = −1: special;
* otherwise: b.

Use b also for h > 9 and at the very top. For every ordinary step the
upper label may independently be a, b or c. At a special step allow
the ordered transitions

    a→a   a→e   e→b   b→b   c→b.

Require e always to be followed immediately by a special step to b.
Thus e cannot precede an ordinary step or occur at the bottom.
The checker counts loads for all four rows and all 302 indicated joins
with |x| ≤ 12 and 9 ≤ h ≤ 12. Other pairs share no window. In particular
e is a one-pair edit of a that allows switching to b on the next
special step instead of propagating a down a long chain.

## Online insertion without a cascade

Label the new packet from its current predecessor. On a special step
use a after a, otherwise b. That predecessor cannot be e: its mandatory
next step of height nine would leave no legal insertion space.

Only the old successor and possibly the packet after it need attention.
If there is no successor within vertical distance 12, stop. Otherwise
the successor previously had no predecessor or an incoming height at
least 18. So it was b, as was its entire following run of special steps.
Recompute this successor's label by the same rule, treating the new
packet as its predecessor.

* If b or c results, the following labels need no change.
* If a results, leave a there. If exactly one special step follows,
  put a at its lower end. If at least two follow, put e at the lower
  end of the first one and leave the next b untouched.

The run's exit, if any, is ordinary and accepts all its possible upper
labels. This preserves the transition invariant under arbitrary arrival
order. Replacing b by a, c or e changes 3, 1 or 4 pairs respectively.
The second edit occurs only when the first changes to a via a step of
height 9 and |x| ≤ 8, followed by (−1,−9); both edited centers are within
Chebyshev distance 18. The same strategy clips to straight open W10/W12
strips and the 20×20 square, with the same convention as in README.

## Why an irrevocable policy cannot do this

For convenience swap axes in the counterexample. Now it is the first
coordinate that must be separated by nine. Start at (0,0). Pick the
positive or negative first axis, writing coordinates in that orientation.
Play at (36,0), then (18,c) for |c| ≤ 2. Lastly insert either (9,y) or
(27,y), |y| ≤ 5. These are physical points on the full plane; restricting
the Black centers to 11 transverse coordinates does **not** restrict
the windows to those 11 coordinates.

For fixed c the unchanged endpoint packets must allow a **single**
middle packet with both seams safe against all eleven insertions on
their respective sides. Compute the two seam relations as in README,
with its unconditional passes, using offsets (−y,c−y) and (c−y,−y)
respectively relative to the two insertions. The opposite far anchor
is at least 27 away. Boolean-compose the relations through that one
middle packet, then intersect over the five possible c. Thus the
endpoint packets cannot be reselected after c is known.

The resulting necessary relation has 10,346 endpoint pairs in 340
nonempty rows. **No initial packet and its longitudinal reflection
both have a nonempty row.** Choose the direction with an empty row;
after the far endpoint is fixed choose c, then the failing insertion
after seeing the middle packet. As in README the witness sequence can
depend on the fixed policy. It breaks the reserve, not the game.

Run `python3 -B vertical.py` beside `check.py`. No solver or data
files are needed.
