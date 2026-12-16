# A radius-two board rule for the **original W10** windows

This is the W10 construction of
`g7-bounds-and-constructions-v1/constructions/verify_phase1.py`,
**not** the other 232 on five-point crosses. Every originally certified
window is kept. No new density is claimed.

The two halves of a twelve-point switch need to communicate, but the
board can do it. Whether site 2 is occupied tells the far half when
an earlier reply has already crossed the cut. That lets 7 decide even
though 9 is outside its observation radius. Both the lookup and every
non-pass reply have **Chebyshev radius at most two**, without history
or auxiliary state. Under the original short duties radius one fails.

Black starts. White only blocks and may pass. Extra White stones
anywhere are harmless; compulsory fillers beyond the stated distance
when there are no nearby vacancies are not radius-two replies.

## Physical pieces and labels

Translate by (6,−6),(5,5), area 60. In order A through H use origins

    (4,2) (4,−3) (2,5) (1,0) (0,2) (0,6) (3,2) (3,−3).

A has offsets in order 0 through b (hexadecimal):

    (0,0) (1,1) (1,0) (2,0) (0,1) (0,2) (−1,1) (1,−1)
    (3,0) (4,−1) (1,−2) (2,−1).

Transpose the offsets for B. Use the first eight, negating y, for
C through F. Use (0,0),(1,−1) for G,H.

Each of G,H guards 01 by taking the mate if available. C through F
have duties 01 023 135 045 146 127 067. A and B have duties

    01 045 146 135 023     89 8ab 79b     127a.

The original 0238 is strengthened to 023. The two ledgers imply the
same set of 232 seven-windows on this tiling, not just equal counts.

## Local rule

A string of response candidates always means take the **first vacant**
one, passing if there is none. All colors are read just after Black x.

For the eight-site pieces use all their duties. For x in 0 through 6
of a twelve-site piece use only its first five duties above.

1. If neither 0 nor 1 is White, answer either center with the other
   center. For all other x take 0 on an eight-site piece, 1 on a
   twelve-site piece.
2. Otherwise fill a sole remaining vacancy of an unhit listed duty
   containing x (in listed order).
3. If this is a twelve-site piece, x=2, and 1 is not White, try 7a.
   Otherwise try 01.

For x in 7,8,9,a,b of a twelve-site piece:

    8 not White:
        x=8 or b                    try 9a
        x=9                         try 8
        neither 8 nor b Black       try 8
        otherwise                   x=7: try 2; x=a: try 8b

    8 White:
        x=7                         if a Black try 2b, else try b
        x=a                         try 2
        x=b                         try 97
        x=9                         try b

**The feedback bit.** Compare Black/White sequences 9/8, a/2 and
a/8. Now Black plays 7. The only difference visible within radius two
is site 2. In the first case 79b forces b. In the second, blindly
copying that response loses: Black 1 would fork 0 (01) and 2 (127a).
Taking 2 instead settles the crossing. This explains the distinction
in this rule, not a claim that every possible strategy needs this bit.

## Reproduction and scope

Run `python3 -B check.py`. The physical move function masks out
everything beyond radius two. From every reached local coloring the
checker separately explores each Black move and its prescribed reply,
and every possible unsolicited White stone. After each transition an
unhit duty must have at least two vacant sites. Thus before every Black
move the duties are safe, regardless of interleavings. There are 60,128
colorings and 225,265 Black branches per twelve-site orientation,
1,545 colorings on the eight-site shape and 6 on the domino.

The separate coordinate check reconstructs tiles by their actual
translation vectors and enumerates all 240 starts for both ledgers:
H,V,NE,SE = 57,57,60,58. For representatives (x,y), set
k=floor((x+y)/10), r=x+y−10k, t=(x−5k) mod 6 and use (t,r−t).
Uncredited starts: H (0,7),(1,1),(0,1); V (3,−1),(2,5),(2,4);
SE (5,3),(5,−2).

On a fresh eight-site piece Black 0 forces White 1. Black 6 then
forces White 7 by 067, a distance of two. This proves sharpness only
with the original local obligations. It is not a lower bound for the
232 windows stripped of their local duties or for bare G7.
