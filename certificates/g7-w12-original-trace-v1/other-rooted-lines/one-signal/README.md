# Exact one-signal substitution, including cyclic observers

In the alternating pure-blocking game, one station may expose **many**
contacts but communicate a single bit: has Black filled *any* of them?
Exactly **one** common test point suffices to classify the station against
every monotone use of this bit. This is an outcome equivalence. It does
not prescribe who owns any physical window, a deadline by which a
particular contact is completed, or a solution of unrestricted G7.

## Rule

Black moves first, one vacant point per move. White blocks, and may pass;
Black wins on occupying a whole losing set, including a local duty. Extra
White stones never hurt White. At a Black turn work with residual sets:
discard White-hit sets and remove previously played Black points. An empty
set is already full; an empty family never fires.

Take disjoint boards. On board i there are mandatory duties F and an
event E with contact family C: E is true if some member of C is entirely
Black. Contacts may overlap, meet duties and have different lengths.
Any other loss is specified by **one arbitrary monotone Boolean function**
of the E's and of any remaining raw Black points. In particular a signal
can be read repeatedly, in a threshold or in an observer with cycles in
its incidence graph. Replies can use all histories and cross boards.

Classify each board by local Black-first games, stopping at the first fit:

* **B**: F itself loses; the global game loses for White.
* **H**: White can guard F and all C; replace E by false.
* **S**: White can guard F and all c union {p}, c in C, with the **same**
  fresh point p, playable by either colour; replace E by one ordinary
  playable point, reusing that point everywhere this bit occurs.
* **N**: otherwise; replace E by true.

Delete the board and its internal duties after the replacement. The
reduced game has **exactly** the original winner. In particular N need not
mean that Black can force a *specified* contact against every defence.

## Product lemma and proof

On two disjoint boards X,Y with local duties, require in addition that
not both events fire. Equivalently the crossing family consists of
**every** c union d for c in C_X and d in C_Y. If neither side is B, this
is White precisely when one side is H or both are S.

For H play independently. For S/S play both local marked games, ignoring
irrelevant Black moves. The first time a policy requests White on its
marker, say on X, record that virtual reply there. On Y treat its still
untouched marker as taken by Black and play the winning White reply
**physically on Y**, or pass if no reply is needed. No Y contact could
already have been full at its last Black-turn state: Black could have
taken the marker to win immediately. From now on Y guards every contact
and X only its duties. There is just one transfer. White passes or
nonessential plays may be implemented by extra spare stones with the usual
virtual history convention (if a desired reply is already White, pass).

For necessity use induction on the number of real vacancies. A dead
internal position loses. If a contact is already full the opposite side
must be H. Otherwise suppose neither is H and X fails the marked test.
Say X is *rescuable* if a single free White gift there makes X H.

* If X is rescuable, a winning Black opening of its marked test is a
  real point x: opening on the marker would allow the rescue. If White
  leaves X, its local duties after x lose (White taking the marker would
  have left just those duties). If White stays, X still fails the marked
  test and Y is unchanged. Apply induction.
* If X is not rescuable, Black opens on Y with a winning attack on Y's
  H test. A White reply on Y cannot restore H, while X is unchanged.
  If White goes to X, that side still cannot be H. Now **Y** fails the
  marked test: playing its marker would leave the H attack without a
  saving White reply. Thus the failing side can switch; apply induction.
  A pass cannot do better.

Openings in this argument exist whenever needed: a surviving local board
with no complete contact and no vacant point is H. This proves the lemma
without any restriction on crossing replies. In particular a non-S test
can fail by opening on its marker; one must not assume it always gives a
real local forcing move.

To substitute one board, let O be the remaining observer, R its other
inputs. Write
```
O(E,R) = O(false,R) OR [ E AND O(true,R) ].
```
The entire rest of the board is Y. Add O(false,R) to its local duties,
and take all minimal witnesses of O(true,R) as its contacts. The bracket
is now a complete product. The lemma sees X only through its class.
False, a free singleton, and true with no internal duties have classes
H,S,N respectively. Substitute and repeat. The classes are distinct:
testing against true distinguishes H; testing against a free singleton
distinguishes S from N.

**Scope check.** After inclusion-minimalizing the losing sets, a cut
whose mixed sets are a complete Cartesian product of their two
projections can be reduced immediately. This includes an arbitrary
number of contacts at either end. The converse syntactic check also
holds for a single event on either side of the cut: after removing
crossings absorbed by duties on either side, and minimizing each
projection, a product remains. One cannot collapse *different* output
bits merely because they use the same board. With no duties, the two
edges xu,yv are defended by pairing; all four edges between {x,y} and
{u,v} lose. A missing off-diagonal entry matters.

## Weighted simultaneous pressure

Suppose the additional loss is total weight of firing signals at least
K, with nonnegative weights. Write z for the sum on N, and list the S
weights in decreasing order w1,w2,... . For live boards the exact value is
```
v = z + w1 + w3 + ... .
```
Black can attain at least v **or break a local duty**, and White can
keep the duties and the total at most v. These are simultaneous, single
game quantifiers, not a union of outcomes on separate histories.
Indeed the reduced board consists of the ordinary S points. Greedily
taking a largest available point as Black secures at least half rounded
up of each leading prefix; the corresponding greedy White rule caps each
prefix at that same number. Sum by consecutive weight differences.

If every threshold loss additionally needs the **same** new Black
marker, replace the odd indices by even ones: Black must take the marker
first or White can take it, and White now has first choice among the S
points. In particular for an unweighted integer threshold the class
(2=H,1=S,0=N) is clamp(2K - 2 #N - #S, 0, 2). A repeated signal is
still one point; distinct copies are not free.

## Finite witnesses and infinite boards

The substitution remains exact for countably many disjoint finite
boards and a monotone observer given by a union of **finite** witnesses.
This does not include a density-at-infinity losing rule as a primitive.
For either game a Black win has a finite losing subfamily: otherwise,
for increasing finite subfamilies choose White policies extended to
irrelevant moves by passes. Tabulate a reply (or pass) for every finite
sequence of distinct Black points, with arbitrary entries on infeasible
histories. Extract a diagonal subsequence along which each entry is
eventually fixed or escapes every finite set; read an escape as a pass.
Any Black sequence completing a given finite losing set must have some
earlier reply equal to a later Black move, a finite disjunction preserved
in this limit. Hence no legal such sequence exists. An occupied suggested
point can be replaced by a pass: a previous White stone already does the
work, and a previous Black point cannot obstruct a later distinct Black
move. This gives a White policy. Finally any finite losing subfamily in
either game uses only finitely many modules and observer terms. Include
their complete internal duties and all witnesses for these terms on the
selected modules, apply finite substitution, and use monotonicity in the
other game. This proves the claim in both directions.

## Two useful checks

1. On the eight-cell shared ring numbered 0=(0,0), 1=(1,1), 2=(1,0),
   3=(2,0), 4=(0,1), 5=(0,2), 6=(-1,1), 7=(1,-1), keep only
   045,067,146,127. Each of 56,37,24 alone is S. The joint bit
   56-or-24 and 37-or-24 are S, but 56-or-37 is N. Thus identical
   individual classifications do not suffice. This is a local test, not
   a claim that the removed duties or any full plane are covered.
2. Take two genuine sevens along the positive axes from p=(0,0).
   Write x,a and y,b for distances 1,2 on their respective rays. Add
   the hard pair xy. Pair each point at distance t=3,...,6 to the private
   mate (t,-1) or (-1,t) on its ray, giving eight additional hard pairs,
   21 points total. These pads can be paired defensively or charged first
   by Black on their ray ends, forcing their mates. The effective extra
   losses are pxa and pyb. The p board is S and the other board is S
   for the common signal xa-or-yb. Neither contact alone is H. Requiring
   p to answer two independent markers would fail. Static pairing also
   fails: the hard pairs are compulsory, leaving p needed on both lines.
   A direct policy, with the last column covering all remaining live
   duties, is:
```
Black    White    remaining pair
p        x        yb
x        y        ap
y        x        bp
a        x        yb
b        y        xa
```

Run `python3 -B check.py` with assertions. It checks the physical fan and
the ring, 5,050 unordered products of the 100 live labelled three-point
contexts, 34,560 direct comparisons over all 20 monotone Boolean
functions of three two-point boards, and 4,096 weighted and marked tests.
These regressions are not used as a substitute for the general proof.
