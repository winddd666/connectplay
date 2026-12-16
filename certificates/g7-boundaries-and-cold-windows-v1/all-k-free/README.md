# A sharp delayed-matching threshold for every k ≥ 6

Pure blocking on the integer plane; a win means all k sites of a
horizontal, vertical or diagonal length-k window belong to Black.
Black moves first. At a given Black turn let M be a matching on empty
sites. An *activated* window contains Black but no White; a *cold*
window is all empty. A window is *paired* if it contains both ends
of some edge of M. A free site is empty and outside **all** endpoints
of M, including pairs going out of the window.

Suppose all activated windows are paired. Four free sites per unpaired
cold window guarantee survival for k more Black placements. Three do not,
even if **the same M** has met the three-free and activation requirements
after every White move since the empty board. The example is a legal
cooperative prefix, not a strategy to force that prefix against White.

## Upper defense

Answer at the mate whenever Black hits an untouched pair. Taking an
endpoint voluntarily also permanently blocks that pair. A win within
k more moves would require every new Black placement in the same
initially unpaired cold window. On the second initially free placement
(by move k−2 on any winning attempt), the physical line is determined.
If there is a gap between new Black stones, block there. Otherwise close
the left side of the contiguous run in a fixed orientation. This leaves
at most one length-k candidate, to be killed at the third initially free
placement (by move k−1). If there is no candidate, play any legal
discretionary reply. An already closed side counts as closed. This
argument also applies with boundary truncation and for k ≥ 4.

## Crossing arms and compulsory replies

Use coordinates (x,−j). First describe a horizontal arm; add its transpose.
Keep the axis x = −1,…,k−1, j = 0 vacant. For each i = 2,…,k−2 the
falling diagonal Pᵢ consists of (i+j,−j), j = 0,…,k−1. Pair its first
two sites (j = 0,1), and prefill all others with Black. Let W consist
of the following six White segments, plus their transposes:

| name | sites or line | range (inclusive) |
|---|---|---|
| A | (j,−j) | 3 ≤ j ≤ k |
| B | (1+j,−j) | 2 ≤ j ≤ k |
| C | (k−1+j,−j) | 1 ≤ j ≤ k−1 |
| D | (x,1) | 4 ≤ x ≤ k+1 |
| E | (x,−k) | k+2 ≤ x ≤ 2k−2 |
| F | (k+j,−j) | 1 ≤ j ≤ k−2 |

These colors and pairs are disjoint. On every horizontal or vertical
line there are at most k−3 pair endpoints. On x+y constant any
unpaired window meets at most two, since only one i per arm contributes
and it contributes a pair. On x−y constant at most two endpoints occur:
the two arms have opposite signs there. Thus even before accounting
for colors, every unpaired window has ≥3 sites outside M.

After the prefix below, Black takes (0,0). The two axes together with
their respective Pᵢ intersect only there. Choose the branch untouched by
White's response; say it is horizontal. For i = 2,…,k−2 take (i,0)
and force White at (i+1,−1), on pain of immediate defeat on Pᵢ. Then
take (1,0). This completes x = 0,…,k−2 with both ends open. The
remaining end wins on Black move k. If White deviates, completing the
threatened Pᵢ is no later. Conversely the mate rule keeps activated
windows safe, and a cold window needs k Black moves, so this is exact.

## Why the six segments shield every prefill

Write s=x−j=x+y and r=x+j=x−y. A Black site in the horizontal
arm has 2 ≤ s ≤ k−2 and 2 ≤ j ≤ k−1. Check each direction.

* At fixed j it lies between B and C, with only k−3 intervening sites.
* At fixed x (4 ≤ x ≤ 2k−3), it lies below D if x ≤ k−1, otherwise
  below C. It lies above B if x ≤ k+1, otherwise above E. In j these
  bounding values are −1 or x−k+1 above, x−1 or k below. In each
  case the open interval has fewer than k sites.
* At fixed s=i, a length-k window through the prefill either starts
  at j ≤ 0 and contains the designated pair, or starts at j ≥ 1
  and contains E at j=k.
* At fixed r (6 ≤ r ≤ 3k−4) the prefills form the interval
  max(2,ceil((r−k+2)/2)) ≤ j ≤ min(k−1,floor((r−2)/2)).
  The next larger j is on A or B when r ≤ 2k+1, otherwise E.
  The next smaller j is on C or F when r ≥ k+1. In this case there
  are at most k−2 intervening sites. For r ≤ k use D at j=−1
  instead; even including j=0,1 there are at most floor(k/2)
  intervening sites.

All directions are also shielded on the transposed arm. White does
not already have k: on r constant the arms are separated by sign,
and at most one each of A/B and C/F can occur by parity, plus D,E.
At fixed s the long segments A,B,C,F have distinct s, each has
length ≤k−1 and avoids j=0. Any D point at the same s is separated
by j=0, and E has s outside these four values. The transposed long
segments are separated on the other side (no axis site with
0 ≤ x ≤ k is White). On other s there are at most four sites.
Rows with negative y come only from the horizontal arm (≤4 sites,
or k−1 in row −k); row y=1 has only D, row 0 is empty. Other
positive rows come only from transposition; each original column
meets at most five of A,…,F since D and E have disjoint x ranges.
Columns follow by symmetry.

## Legal prefix and invariant at every round

Install the central White screen first. For each such White move,
first place a remote Black stone centered at (10kt,0), with a fresh
positive integer t. In M include, for each of the eight unit compass
rays from that center, the pair at distances 1,2. Every length-k
window through that stone contains such a pair. No unpaired window
there has more than three endpoints: on a line through the center
there are two pairs, and on any parallel offset line at most three
sites of this 16-site star. Next place the central Black prefills one
at a time, answering with isolated White stones at (−10kt,0) for
successive positive integers t. Distinct regions are too far apart
to share a window. None of these moves touches an M endpoint.
The screens are in place before any central Black stone, so the
activation and three-free tests hold at **every** completed round
for that one M. No k in either color has occurred.

Run `python3 -B verify.py` for direct spot checks of both arms, all
relevant geometric windows, the remote star, and both forced finishes.
The proof for all k is above; the sample is not an extrapolation.
For a smaller k=7 example on a 20×20 square see `three-free`.
