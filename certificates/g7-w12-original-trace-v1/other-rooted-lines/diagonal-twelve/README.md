# A twelve-point switch across the W12 seam: 232/240

The two old boundary pairs need not both remain hard. Join them to an
eight-ring and ask **which actual sevens would lose their last local
witness**. Three old duties can be made longer, and a fourth dropped,
because some formerly covered lines also have a witness elsewhere.
This creates room for a new three-point duty. Its four translations
along a horizontal seven give four additional real windows per
period. A reflected switch adds four vertical windows at the same time.

The old comparison is specifically
[diagonal-plus/w12_alt](https://github.com/winddd666/connectplay/blob/9b023d138c1487302ee33f168910a2380e3af3f3/certificates/g7-w12-original-trace-v1/other-rooted-lines/diagonal-plus/w12_alt.json). All 224 of
its plane windows are kept. For empty infinite-board pure blocking,
the new lower bound is **232/240 = 29/30 ≈ 96.667%**. This is higher
in density than 15/16 but is **not** a superset claim relative to the
classic shared-ring tiling. Nor is it 31/32 or a full defense.

## Construction

Use the translations T=(5,−5), U=(1,11) and width-12 bands in r=x+y.
Repeat every listed group by all hT+kU. The old piece order is zero-based,
reproduced verbatim as coordinates in check.py. The new groups are

    A = old (1+U), 4, (6+U)       in this order
    B = old (3+U), 5, 8           in this order

where i+U translates all of piece i. Other old pieces 0,2,7,9,10,11
are unchanged. Thus every point belongs to exactly one actual group.
In A the local coordinates in order are

    0=(5,7)    1=(6,8)    2=(2,7)    3=(3,6)
    4=(3,7)    5=(4,7)    6=(2,6)    7=(2,5)
    8=(1,6)    9=(3,8)   10=(3,9)   11=(4,8).

The following old and new duties use local bit i for point i.
A duty is a set Black may never complete. B is the image under
(x,y) ↦ (9−y,14−x), reordered as specified above.

    A old  3 12 52 168 196 328 536 772 3072
    A new  3 12 53 168 196 328 1560 2562 3073
    B new  3 13 42 134 338 1600 2097 2816 3072

Thus 52→53, 536→1560 and 3072→3073 lengthen old constraints;
772 is retired, not a real seven. The new duty 2562 on (3,8),(4,8),
(6,8) is deliberately **not** a contiguous triple. Its span of four
cells is what buys all four starts (x,8), x=0,…,3. B adds the starts
(1,y), y=5,…,8. No responsible cluster uses a point of a different
translate in place of the real one.

## White policy and timing

After each Black move, answer only in its own group. For an unchanged
pair take the other end; for an unchanged ring use the usual center
move then match the three remaining outer pairs, replacing a stolen
outer point by the surviving center. Equivalently run the following
algorithm for all groups, including the twelve-point ones.

At a Black turn erase every White-hit duty and subtract Black points
from the others. A target of size at most one is lost. If disjoint
free pairs hitting all remaining duties exist, set the value to zero.
For the pairing search choose a shortest target, try its possible
pairs, erase hit duties and remove both chosen points from all other
duties. Otherwise the value is one plus the maximum over Black moves
of the least value after a legal White reply (an infinite child means
failure). Choose a minimizing reply, with ties going to the lowest
index. At value zero retain one fixed pairing; in case of surplus
cells pair these arbitrarily too. All groups have even size.

The exact worst-case switch time is **four local rounds** in each
new group, for its nine specified duties. This is neither a lower
bound for arbitrary defenses of the real sevens nor a delay imposed
on other groups. The selected first replies indexed by Black's local
move are

    A   1 0 3 2 0 3  3 3  3  1  0  0
    B   1 0 1 1 0 1 10 1 11 10 11 10.

The script replays all 12·10·8·6·4·2 = 46,080 ordered complete Black
histories per group against the policy, plus the pair and ring. No
history needs more than one answer per Black visit. Disjoint groups
allow arbitrary interleaving from empty.

There is genuine two-way traffic across the boundary r=11|12:
at A's first Black (3,8) **every** safe answer is among (4,8),(5,7),
(6,8). At B's first Black (1,11) the entire menu is (1,8),(1,10),
(2,9). An outside pass cannot help, since even some local replies
fail and a White gift can only help White. These are compulsory under
the nine local duties even with shared history and arbitrary replies.
For any finite word of directions choose a new translate along T
for each visit, A for one direction and B for the opposite. The
previous replies were all forced inside previous groups, so the
visits can be consecutive in a **single** game. No compulsion is
claimed after relaxing the local duties to real sevens only.

## Orbit ledger and optional independent switches

Represent a start by t=0,…,4 and r=0,…,11 at the actual point
(x,y)=(t,r−t). For every one of its seven points use Euclidean
division k,r′=divmod(x+y,12), h,t′=divmod(x−k,5). Each (r′,t′)
identifies exactly one representative point; subtract its two
quotients from (h,k) for the actual group translate. Require an
entire duty inside the same translate.

| Guaranteed | H | V | NE | SE | Total |
|---|---:|---:|---:|---:|---:|
| Old plane | 53 | 53 | 58 | 60 | 224/240 |
| New plane | 57 | 57 | 58 | 60 | 232/240 |
| Entirely in one band, either version | 29 | 29 | 0 | 60 | 118/120 |

There are 60 starts per direction on the plane and 30,30,0,60
in-band starts respectively. Remaining uncredited representative
starts in **actual (x,y)** coordinates are

    H   (3,−3) (3,3) (4,3)
    V   (1,4)  (1,9) (1,10)
    NE  (2,0)  (3,6)
    SE  none.

Only (3,−3) H and (1,4) V are complete in-band gaps. Uncredited
does not by itself mean Black can win against every policy.

The checker proves more than set containment. For each old window
it finds a **single physical group** that covers it in both its old
and new modes. Every new window has precisely its displayed new
group as witness. Hence one may independently switch any subset
of A and B translates, even nonperiodically: there are four new
guaranteed windows per activated group and no retired old windows.
An unactivated group uses its original ring and two independent
pairs. With all A and B on the advertised density follows.

Run `python3 -B check.py` with assertions enabled. No dependencies
beyond the standard library. If the old JSON is adjacent, its exact
coordinates and periods are checked too.
