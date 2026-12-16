# Starting the switchline without an outside seed

A first station can donate a live ticket, or it can close the seam
with one stone. In the latter case the next station must also guard
a horizontal window which used to be prepaid. This changes the optimal
spacing of transfers.

This extends **diagonal-switchline**. Run `python3 -B check.py`; the
sibling checker is required and its SHA-256 is pinned. The previous
proof supplies the local F tests, window receipts and three-station
reserve. No White 50 is required.

## Exact one-round classification

Use n≥2 consecutive 32-point stations numbered 0 to n−1 along E.
Station 0 retains its original P,R5,O duties. Give it any one old-safe
Black/White round. At all later stations assume just 36 Black and 49
White and change to F. All other blocks are fresh with old duties;
in particular the exterior R3 beside station 1 is available. Require
all old real sevens and the designated local duties. Of 64 old-safe
rounds in station 0 (25 O, 25 P, 14 R5), exactly these ten work:

| type | Black → White in station 0 | additional SE copies on this line |
|---|---|---|
| ticket | 36,37,42,43 or 48 → 49 | 3n−1 |
| hard | 2,8,14,15 or 25 → 26 | 3(n−1) |

These are guaranteed listed copies; not a density gain. Each later
station pays three, and in the ticket case 49 pays two more. The
classification concerns the specified start, not unrestricted play.
The old-safe test includes all ordered choices: ignoring the attacked
old block even for one opening response would already lose there.

In the frame of station 1, the two seam windows are p₀∪Z₁ and r₀∪q₁.
The extra horizontal seven from (−1,−2) splits into 42,49 in station 0,
55 in R3 and V={2,8,15,21} in station 1. These three windows are all
that needs reconsidering from the earlier proof.

* Ticket: 49 pays the horizontal. The first station supports Ty with
  all old duties, so open this first seam. It cannot hold p hard.
* Hard: 26 pays both seam windows. Station 1 can hold F+V+p at once.
  Thus close the next seam too, by q in station 2 if present.
* Other O starts: the checker constructs at most five ordinary forced
  pairs filling T. An untouched P gives 26→25, 14→2; now p is full,
  and F+Z is lost next door. This also excludes every R5 start since
  the untouched O can fill T by the forced sequence below. In particular
  50→49 fails even though 49 pays the horizontal.
* Other P starts: charge O by 49→37, 42→36, 50→48, 56→57, 32→44,
  38→43. Charge R3 by 6→7, 55→1. The checker fills any missing Black
  26 in at most five forced pairs. The horizontal and second seam
  window now require F+V+q, which is lost.

## Transfers

Use the preceding paper's three cost models. For ticket starts set m=n.
For hard starts set m=n−2. The sharp respective costs are

    permitted links     floor(m/2)
    actual transfers    floor((m+1)/3)
    mandatory play-out  twice the actual-transfer bound.

For hard starts, Black can first charge O and R3 as above, reducing
the horizontal to V. The checker then fills r in station 1 by twelve
forced pairs of F+V. Thus station 2 must hold q. None of these moves
allows an advance payment, so for lower bounds it suffices to analyze
the m remaining stations, the first now required to hold q. Exterior
R3 is an unchanged auxiliary block: the two necessary setup moves
there are local, and adding its even remaining vacancies for play-out
does not affect transfer parity.

In both cases the m-station line starts with a left wing: it supports
Ty and cannot hold p (for the hard start by F+p+q). It may finish alone
if m=1. If m≥2 the first link is compulsory: press p until full. By the
last-move lemma of the earlier proof, only its final response can leave,
and that response must enter the second station or F+Z loses. In the static count, the
triples not containing this link require other links: the
max(0,m−3) consecutive triples starting at position two or later each need an
internal link, at most two per link. Opening odd-numbered seams starting
with the first attains the bound, using the earlier one-closed-side
strategies in the suffix.

For dynamic cost, attack the first pair as above then disjoint triples.
That first forced transfer touches both stations and cannot prepay the
suffix; the earlier distinct-stations argument applies unchanged. For
the upper bound partition into triples, with a last singleton if m
leaves remainder one, or a **first** pair if remainder two. Close every
cut between parts. The pair uses Ty on its left and p+Zx on its right.
The first wing of a triple needs only Ty if there is no q imposed.
Each pair or triple spends at most one useful transfer, plus one balancing
transfer if every point must be occupied. For m=0 all costs are zero.

After any such batch ending with a station still committed to p,
another qualifying triple can be appended online as in the prior
construction. This does not presume that future Black moves cooperate.
