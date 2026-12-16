# Two rounds: a centered 17 × 19 rectangle is exactly the obstruction

Pure blocking on an axis-aligned integer rectangle (possibly an infinite
strip or the plane), with the four usual directions. Assume both dimensions
are at least two. Only true seven-cell segments entirely on the board count.
After **each** of White's first two replies, allow a new matching M of empty
sites, with no retention or locality condition other than those stated:

* Every seven with Black and no White contains a whole pair.
* Every completely empty seven with no whole pair has at least five cells
  outside **all** pairs, even those reaching out of that seven.

Call this the five-free reserve. Radius R means each endpoint is within
Chebyshev distance R of **some current Black stone**. It is not the
distance between mates or a bound on White's moves.

**Theorem.** Fix the first Black site O. White can maintain the reserve
against every legal second Black move at radius four **if and only if**
there is no 17 × 19 rectangle of sites centered at O in either orientation.
When such a rectangle is present, radius five is both necessary and
sufficient. More precisely, one can always do it with at most **one**
endpoint outside radius four, and it need go only to radius five.

Thus for the worst first Black site the transition is between 18 × 18 and
19 × 19 squares, and between widths 16 and 17 on straight infinite strips.
The threshold does not assert that four is *minimal* on every smaller board.
This is an opening certificate, not a perpetual defense or an actual Black
win. The obstruction allows White arbitrary replies, arbitrarily many
auxiliary pairs even in cold windows, and full rematching after Black moves.

## Positive: only the edge decides between the two policies

Run `python3 -B four.py`. The checker tests both policies in the actual
plane before any boundary restriction. Coordinates are relative to O.

**East.** Reply (1,0). Every legal second Black move except (2,0) permits
the reserve at radius four on the plane. For (2,0) there are two options:

* On the plane reply (1,1). The fourteen pairs in FIFTH have just one
  radius-five endpoint, (7,−5), paired with (6,−4). All other 27 endpoints
  are within four. All the actual White replies in this plane policy are
  adjacent to the latest Black site.
* If the board lies in x≤7, reply (1,−1) using SIDE instead. The only
  violations on the plane start at (2,0) and end at (8,0) or (8,6).
  Neither is a window on this board. No fifth endpoint is needed.

**Northeast.** Reply (1,1). Every second move except (−3,0) or its
transpose works on the whole plane at radius four. For (−3,0) reply
(−2,−2) and use CORNER: exactly one seven fails, from (−9,6) to (−3,0).
For (0,−3) transpose. Thus the reserve holds whenever x,y≥−8 on the board.

To select a policy, let a,b be O's distances to the nearer vertical and
horizontal sides (infinity for a missing pair of sides). If either distance
is at most seven, orient East toward such a side. Otherwise the absence of
a centered 17 × 19 is equivalent to a=b=8; put both nearer sides in the
negative directions and use Northeast. The same plane East policy with
FIFTH always supplies the general upper bound.

Simulate the prescribed White stones. If one lies outside the board or is
already an actual White, use any vacant neighbor of the latest Black stone
instead. There are at least three neighbors and at most two earlier stones
other than that Black. Every simulated White on the board is still an actual
White; the next actual Black therefore remains legal in the simulation.
Drop pairs extending outside or touching actual White. A live in-board
window loses no internal pair and no unpaired cold window loses free sites.

### Replay anatomy

The first-turn star pairs the distances (1,3) on both coordinate axes
and (1,2),(2,3) on the respective diagonals, on both rays of each line.
Drop the pair touched by White. For a second move at distance ≥13 use a
second copy with the same relative reply. These supports have radius three,
so no seven meets both. For closer moves the checker tests **all 623**
legal sites for each policy:

| policy | two stars | table | other complete patches | boundary cases |
|---|---:|---:|---:|---:|
| East | 398 | 220 | 4 | 1 |
| Northeast | 370 | 247 | 4 | 2 |

The short tables `east.txt` (114 rows) and `four.txt` (129 rows) use
reflection across the horizontal axis and transposition respectively.
Each row is x y dx dy code: the second Black, White's displacement from it,
then one two-character code per pair. First character 0–3 uses the four
directions through O, 4–7 uses them through the second Black; order is
horizontal, vertical, rising, falling. The second character indexes signed
offset pairs in OFFSETS by ALPHABET. All codes are checked geometrically;
no search solver is needed. Cases not tabulated try the two diagonal star
orders, dropping pairs touched by stones. For every witness the checker
enumerates every actual seven through Black or a marked endpoint. No other
window could violate the reserve.

## Negative: Black chooses a different separation after seeing White

Run `python3 -B check.py`. Take a centered 17 × 19 subrectangle. Restriction
cannot hurt the reserve: no internal pair of an in-box window is dropped.
Whites outside the box are allowed. Place O at the origin. Reflect and
transpose so White's first reply (x,y) has x≥y≥0; in a tie make the longer
side horizontal. Consequently the box has half-extents (9,8), or (8,9)
with strict x>y. Black plays the following legal second moves:

| first White | second Black |
|---|---|
| (1,0) | (2,0) |
| (1,1) | (−3,0) |
| x≥2, y=0 | (−2,0) |
| x≥2, y≥1 | (−2,0) |

Grant White **every** site in the applicable first-reply region of the
box for free. This relaxation is sound: add the White sites and drop
incident pairs, losing no guard in any remaining live window. This includes
the case of the true first reply outside the box. The entire region is used
only as screening, not as a test of legal ordinary play.

The key reduction is to enumerate one side of the horizontal line through
the two Black stones first. If White's second reply is above (below), seed
the lower (upper) closed half, including row zero. For an axial first region
reflection suffices. On row zero, distinguish the three open intervals cut
out by the two Black stones. For the left interval use the lower closed half
minus that interval. For the middle or right interval grant its entire
in-box portion as further free White sites and use the lower closed half.
Skip the singleton middle already occupied in the (1,0) case. An additional
dummy choice outside the box covers replies that meet no tested window.
These cases cover all possible second replies.

First enumerate matching **prefixes** paying the obligations internal to
the seed region. As soon as these hold, retain the prefix and start a new
search on the *entire box*, including all crossing windows. No unchosen
seed site is committed: a new pair may use one or two of them. Every global
solution contains a branch of this enumeration, since each uncovered seed
obligation needs a pair wholly inside its own window and the true second
reply cannot be in that seed. Extra pairs not yet needed can be postponed.

### What the search checks

A seven becomes due if it contains Black, or if it contains three already
chosen endpoints. It ceases to be due when it contains White or both ends
of one chosen pair. Maintain one domain of possible second Whites. On a due
window either restrict that domain to the window or put White outside it
and try **every** pair of unused candidates inside. In the latter branch,
neither new endpoint can be the eventual White. With fewer than two sites
a due window must contain White. Conversely if a window is neither paid nor
screenable, has at least two chosen endpoints and exactly one possible new
site, that site cannot be used: it would create a third endpoint with no
possible internal pair. All such deletions are local to the current branch.

The program indexes the physical windows by bits; u,v,w are the three
binary digits of the number of still-available sites per window. The two
threshold masks track at least one and at least two chosen endpoints.
Adding both ends of a pair to the same window guards it immediately. Thus
to discover unguarded third hits it suffices to intersect the old second
threshold with the union of the two endpoint incidences.

Both orientations together use 29 cases. The deterministic enumeration
visits 2,004,049 seed nodes and passes 6,061 prefixes to the full-box search
(895,442 nodes). None extends. No previous matching, ray pattern, reply
radius, or limit on auxiliary pairs is assumed.

