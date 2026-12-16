# Vertical spacing eight: even hindsight and complete local resets fail

In the radius-three packet model of README and vertical.md, keep the
rule of one White payment per disk and both endpoints of every pair
in the **same** disk. Now allow every old packet's matching to be
completely rebuilt. The exact integral threshold for the five-free
reserve under a lower bound on **vertical** Black spacing is 9.

* At 9, vertical.md gives a bounded-reset strategy for any x coordinates
  and any play order.
* At 8, place the five Black stones (i,−8i), i = 0,...,4. Even choosing
  all five White offsets and all local pairs together, with full
  hindsight, cannot meet the reserve at the final position. This is
  **not** a five-move win in the game.
* The first four positions along this ray *can* all meet the reserve
  using the same sequence of White offsets (1,−2), (0,−1), (0,1),
  (−1,2), with local rematching allowed. This proves sharp length
  for this particular ray, not for all finite configurations.

## Transfer proof

A real seven-window meeting a disk can meet at most one of its two
neighbors: the latter are 16 apart vertically and the disks have
radius three. Allow only the translates of the same 7×7 disk at the
specified centers. Each shared window is handled on its particular
seam, never identified just by slope or class.

For an isolated candidate disk mark its windows as follows:

* Guarded if containing its White stone or one of its complete pairs.
* Otherwise record whether the window contains at least one or at
  least two of the disk's endpoints, even if their mates lie outside.
  Mark a demand if it contains the center or at least three endpoints.

Every private demand fails. On a shared window a demand requires a guard
from the other packet, and a positive load on either side must not
meet load two or more on the other side. These tests are exact: any
guard suffices; absent guards an activated window fails, and a cold
one succeeds exactly when its total endpoint count is at most two.

`python3 -B eight.py` (alongside `check.py`) generates the disk catalogue,
the compatible-seam relation and the reachability sets. It tries every
White site up to half-turn. At a private failure, any valid extension
must add a pair in the failing window, since adding endpoints never
decreases an unguarded load. The search branches on every possible
such free pair. Once all private windows pass, retain this local
packet, and also branch on any optional pair that newly guards a
shared window, resolving any induced private failures recursively.
If a proposed extra pair adds one endpoint to a private window already
loaded twice and with at most two free sites in the disk, the remaining
vacancy cannot supply a pair, so discard that proposal.

This generates a **sufficient catalogue**, not necessarily every
redundant matching. To see completeness, take any valid joint choice
and work up to it by adding only pairs from that choice. Every private
failure can be repaired by such a pair. When no private failure remains,
continue adding any unused pair of the given choice guarding an
as-yet unguarded shared window, and fixing new private failures. When
done, all shared guards of the given choice remain and no shared load
has increased. Do this at every disk. Thus no valid solution is lost.
Missing neighbors at the ends are handled by prohibiting demands
on the outward side.

| Suffix length | First packets possible, upper side open | Also closed above |
| ---: | ---: | ---: |
| 1 | 5,763 | 908 |
| 2 | 2,312 | 121 |
| 3 | 856 | 51 |
| 4 | 66 | 2 |
| 5 | 0 | 0 |

The specific deterministic enumeration retains 23,250 local packets
and 349,920 ordered compatible seams. These are search counts, not
invariant numbers of distinct strategies. The last row is zero even
before imposing closure above. A separate forward pass filters states
by the stated four White offsets and checks closure at each length.

## If the first White move is visible

For the length-three chain, even with the last two White moves chosen
jointly, only eleven first White offsets occur in a closed solution:
(−j,−j), (−j,0), (0,−j) for j=1,2,3, plus (1,−2), (1,−1).
No offset belongs to this set under all four independent coordinate
sign choices. So after White's first move, choose one of the four
reflected chains and the reserve must fail by the third Black move.
This smaller online obstruction does not rely on observing private
pair choices.

The arguments use the entire plane; the fixed five-center instance
also fits inside a 23×51 rectangle (all disks plus a margin of six).
No conclusion about unrestricted cross-disk pairs, responses outside
the disks, or the infinite seven-in-a-row outcome follows.

## Interior version

Even starting with all terminal packets, with no closure test at either
end, four backward seam steps leave 23,250 → 5,556 → 2,019 → 84 → 0
states. Consequently on a longer (1,−8) chain, if each packet is allowed
one endpoint at radius four (White still within radius three), **every
five consecutive disks must include one using that allowance**. Indeed,
to guard a window from a neighboring packet even a radius-four pair
must have one endpoint inside that neighbor's radius-three disk; a
White guard does too. So any outside help to five wholly radius-three
packets is already granted by leaving both outer faces open. An outside
unpaired endpoint can only add load. This gives a lower bound of
floor(n/5) extended packets on the n-chain, not a claim of tightness.
