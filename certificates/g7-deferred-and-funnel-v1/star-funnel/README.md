# The eight-step bottleneck persists without a response table

**Result.** Start from empty in pure blocking. Consider *any* White
strategy satisfying the following two commitments on every history:

* Protect the same 232 Lee classes, i.e. all actual sevens except the
  omissions listed in [two-for-one](../two-for-one/README.md).
* At a cross whose **first stone was Black**, protect WCE, SCN and
  the normalized corner WN. A White-first cross need not protect
  anything locally.

Allow arbitrary shared history, pass, gifts, and replies anywhere. No
choice of station to serve a window, payment list, or ordinary four-cell
contact is assumed. Count individual omitted windows, not classes.

After n complete rounds consider (i) the number hit by White, (ii) the
number safe against arbitrary continuation, or (iii) the number safe
against direct completion (remaining Black moves only in that window).
For **each** count, the best worst-case guarantee over these strategies,
on legal n-round prefixes, is **exactly ceil(n/8)**. A single rule
attains all three guarantees by the [spectrum](../window-spectrum/README.md)
lower bound. This package proves that *even* guarantee (iii) cannot
be higher, by forcing a prefix and attacking each remaining omission
separately. No joint completion of multiple windows is meant.

The upper bound still assumes these short duties; this is **not** a
result about a player protecting real sevens only. Run
`python3 -B check.py` for the upper bound. It checks the companion
hash before importing its geometry. The attack does not consult the
companion White response function. Use
`python3 -B ../window-spectrum/check.py` for attainability.

## Concentrate eight Black moves into one real hit

Take the four-station sequence in the spectrum package, or any nonempty
prefix. The first move in each station hits its corner and forces
the mate. The second takes C and forces the remaining vacancy on one
axis. Thus **every** admissible White gives exactly those replies.
Only one omission is hit: SE from (17,8). Black can use many distant
period copies and truncate the last one to realize n rounds.

For any other omitted seven Black can take all its remaining sites in
a prescribed direct order. If White leaves an allowed response region,
Black can instead finish a local duty or an old real seven. In
particular there is no assumption that White would voluntarily spend
moves at the same stations as the reference rule.

## Why White cannot deviate

A *forced* pair follows from one vacancy left on an unhit local duty.
A *fork* means two duties with two vacancies each and one shared vacancy:
take the shared one, then finish either duty. Every use of a local duty
is at a Black-first station, or with its first Black occurring in the
attack itself. Consecutive groups below have disjoint station supports,
so an allowed White choice in one cannot interfere with another.

Start with the midpoint C of the missing seven unless already Black.
At a previously visited midpoint, C forces the remaining axial mate.
At a fresh one, a reply outside the cross gives a WCE/WN fork. Then
work inward from one outer end, and then from the other. Skip sites
already Black. The last group finishes the target, so no threat needs
to be established *after* the winning move.

**SE omission.** Each three-site end contains an outer corner and
one full contact. Take the outer corner and the contact's corner, both
with forced mates, then its other point. If White replies outside the
group, switch to the old true seven numbered −3 through 3 from this
outer end, with increasing indices toward the target midpoint.
Sites 0 through 3 are already Black. Obtain −3 and −2 by locally
forced play, then take −1. Using the already occupied midpoint makes
this work even when a more distant seven was hit in the preparation.
The original seven's midpoint station is not needed again. Each end
uses four stations, for nine including the midpoint.

**NE omission.** The outer singleton is a corner with a forced mate.
The two inner points of an end are normalized S and E of one fresh
station z. Black takes S. Any reply outside W,N,C gives the SCN/WN
fork at N. Then take E. A reply outside the region gives the following
counterattack. Use normalized coordinates at z, step (1,−1); on B
rotate the entire line back. Take the old SE seven from the stated
offset, and the local duty in the station at the stated hub offset:

| White on S | origin | start | hub | duty |
|---|---|---|---|---|
| W | E | −2 or −3 | 2 | WN |
| N or C | S | −4 | 1 | WCE |

The verifier constructs and replays a sequence of forced pairs leaving
these two targets as a fork. It uses all applicable initial colors;
the two offsets in the first row are alternatives, not simultaneous
requirements. Each doubleton's support is the union of the stations
of the three old windows, ten stations. Counting both singletons and
the midpoint gives 23.

## Exhaustion and isolation

For each of the eight start classes and each prefix length 0 through 8,
enumerate every period translation putting **any** support center within
Chebyshev distance eight of a previously used center. Relative station
coordinates need only be searched within five of the center difference,
since the inverse center map has row sum 3/5. Include one untouched
case for greater separation. In that case all colored sites in different
parts are more than six apart. Thus neither membership in a station nor
a real seven can bridge to that preparation.

The verifier checks 986 relative cases after omitting the already hit
window. It verifies the old line labels, station separation, every
scripted local force and fork, that there is no earlier seven in the
moves leading to a punishment, and that direct completion creates only
the intended real seven. The punishment depth is at most 13 additional
Black moves from the prepared position. This number includes the
direct prefix used before deviation.

Every support point lies within 25 of the target start. The four
preparation stations fit inside a fixed small box. Translating separate
preparations by distinct multiples of 100(1,3), a physical period,
ensures at most one can affect an attack. Consequently only the
ceil(n/8) directly hit windows survive on the forced history, even
with completely coordinated White replies.
