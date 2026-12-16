# An actual two-signal fork, with separate duty and parity costs

Run `python3 -B check.py`. This is a conditional, no-loss extension of
the diagonal W10 blocking ledger (232/240), not an improved unconditional
density. Two **different real sevens on the same continuation** force
two outward replies from the same station. If every White turn must
place a real stone and every off-station move counts, there is a third
parity cost.

## Switch

Use the original stations O,P,R2,R3,R4,R5 numbered 0 through 5. Labels
in the checker name their representative points, not identified copies.
Write E=(5,5), T=(6,−6). In fresh P remove the NE pair {9,21} and the
vertical triple {10,16,21}. Install {20,21}: this guards the missing
SE seven starting (−1,4). In R5 remove the vertical triples {40,45,51}
and {28,33,39}. In R4 remove the vertical triple {12,23,29}. Add

| signal | P | opposite station | joint obligation |
|---|---|---|---|
| A | 9,21 | R5: 33,45 | C={9,21,33,45} |
| B | 10,16,21 | R4: 5 | D={10,16,21,5} |

The arms overlap at **21** in P. Check P with both marked obligations
together. It cannot simply absorb D's P arm as hard while retaining
the A ticket. The five displaced duties touch 25 distinct old sevens
(26 incidences). Each must have a physical White stone, a retained
hard subtarget, or C or D inside it. No other commitment may depend
on a displaced short duty itself.

A usable trigger is fresh P and R5, R4 containing only Black 23 and
White 17, with White 56,44 in O, White 34 in R2, White 21 in P−E,
the upper guard U={32,38,43} secured in O, and {55,1,6} retained in
R3+T. Only the actual receipts and live guarantees matter, not the order
they arrived in. One reachable example, from empty and with no other
play, is:

* O: 57→56, 38→44. Here U reduces to {32,43}.
* R2: 46→47, 58→34. R4: 23→17. P−E: 9→21.

These are legal old-ledger replies; play may continue normally without
switching. For this example the checker assigns 16 incidences to actual
White, one each to U and R3+T, four each to C and D. In particular
**three private NE windows of the released pair still have no White**.
A rule requiring them to have been paid individually would miss this
switch. If the trigger is not reached, keep the original strategy.

## Why two signals suffice

In each local game attach a private virtual point to its arm of each
signal. When the local response chooses this point, play virtual Black
at its mate in the opposite station and answer there. A dead virtual
move permits an arbitrary local response. Only the last real response
is played. The station graph is a tree, each signal is consumed on
first use, and a relay through P can consume both in a single turn.
The checker uses ordinary minimax with both virtual points present
simultaneously in P. It never equates distinct physical copies.

After a turn, an arm fully occupied by Black would require its virtual
point to be White (an empty singleton would lose). Its opposite point
is then Black, so the opposite arm cannot even be one unblocked Black
move from completion. Thus the joint target cannot be lost on a Black
move. Unused signals need no future activation. This proves safety and
at most two signal-driven physical transfers.

## Why both transfers can be required

Use the displayed opening, keeping the new ordinary short obligations
and all old **literal** windows. No assumption of fixed reply ownership
or of a particular virtual implementation is made in the lower bound.
After activation, force the following nine exterior replies:

| fresh station | Black→White |
|---|---|
| R5−E | 39→40, 33→28, 45→52 |
| O−E | 57→56 |
| O+T−E | 49→37, 42→36, 48→50 |
| R2−E | 46→47, 59→53 |

The NE seven starting (1,−6) and vertical seven starting (5,−8) now
have **exactly C and D** remaining. All the preceding payments were
forced by ordinary duties. In P, Black 21 forces White 20. Black 9 now
forces a real reply into R5: otherwise 39→40, 45→52 and Black 33 there
would finish the NE seven. Whatever preserving gift is made in R5, it
does not touch the vertical seven. Black 16 in P forces White 22, and
Black 10 forces White 5 in R4. These are two distinct outward replies
on one history, not lower bounds from incompatible plays.

## If every physical placement counts

Count White as crossing whenever the real reply is outside the original
station of the real Black move, **including otherwise irrelevant
fillers**. From the displayed activation all vacancies are initially
even in each station. Each crossing toggles the parity of its two ends.
The two forced crossings leave R5 and R4 odd. Black can keep playing
in R5 until White must leave it (or left earlier), so **three** total
crossings are necessary under this convention.

Three also suffice. On a settled turn immediately retire any remaining
signal at a wholly filled station: its arm already contains White, so
the opposite station can drop that obligation. Stay in the current
station for every ordinary filler if there is space. After the signals are settled, two odd
stations need at most one balancing reply: on exhaustion of one, put
the spare White in the other. If the two signals settle in one relay,
there is at most the same single correction. The only early exhaustion
case is after one crossing with one signal unused. The two odd stations
then are P and the used leaf.

* If P exhausts, first process any necessary virtual reply. If it does
  not send the remaining signal, its arm in P already contains White.
  Retire the unused signal and balance in the used leaf.
* If the used leaf exhausts first, spend the spare in P by treating
  the unused marker there as a virtual Black move. Give the opposite
  unused leaf a free virtual White marker; this can only help. P has
  an odd positive vacancy count and no other free marker, so it can
  answer with a real stone. Both signals are then retired and all
  parities are even.

Extra White on a dead local move only helps. This accounting concerns
one fork with otherwise independent even stations. It is not a sum
rule for overlapping forks or a bound for arbitrary G7 defence.
