# Upper guard and vertical handoff

Run `python3 -B check.py` (standard library). This local extension to
the diagonal W10 ledger can start without the seeded relay. Unlike simply
retiring a duty after all its windows have been hit, four of its five
windows may still be wholly unblocked by White at the time of handoff.

Use O, P and R from groups 0, 1 and 4 of the 232/240 diagonal construction,
in a common physical translate. The checker lists their exact coordinates
and original local targets. The following triggers are optional. Outside
them, use the old safe continuations (or already committed stronger ones)
and never revoke an earlier obligation.

1. Establish the hard upper guard U={32,38,43} in O. On Black 57 in
   fresh O, the ordinary White 56 suffices to add **both** U and
   Q={38,44}, which blocks H(0,1) and H(1,1). For U alone 10 of 12
   fresh entries allow an immediate local switch; only 37 and 56 fail.
   Alternatively the seeded relay's 57 donor and its White-57 recipient
   can both add U with Q, and the donor's later 56→44 remains sound.
   If using this option, the donor's released SE pair must already have
   been paid by the two literal anchors as in the relay.
2. With U secured and P and R **still untouched**, if the next first
   hit in their union is Black 10=(5,−4) in P, put White at
   17=(6,−4) in R. This hits the old gap H(1,−4), a translate of
   H(6,1) by −(5,5). Remove just the V={10,16,21} duty of P and add
   the joint duty D={16,21,5} on P and R. The checker solves their
   combined residual from this point for every continuation. The two
   fragments {16,21} and {5} cannot instead be enforced separately
   by their respective stations against all local attacks.
3. The five literal vertical sevens using V lie on x=5, with start
   y=−8 through −4. The first four contain D; the last contains U.
   No old seven is lost. To witness the actual change, let Black play
   16 then 21 in the joint station, or 21 then 16. White plays 9 then
   5. All three points of V are now Black while the remaining contract
   is safe. At the unseeded opening 57→56, 10→17, none of these five
   sevens has yet received a White stone; U and D are promises, not
   claims that the windows are already paid.

All O duties in step 1 are retained unless using the separately
justified relay. Step 2 does not require O to remain fresh: U must be
secured, meaning it has a White stone or the ongoing strategy ensures
it cannot be completed by Black. The joint P/R game and the O game are
on disjoint sets, so their turns may be interleaved arbitrarily. Extra
White stones only help. If either P or R was touched before the trigger,
do not assume the switch applies. In a length-k seeded relay with k
donors and one closing recipient, the k+1 fan pairs occupy distinct
disjoint translates; **if each also triggers**, they secure k+1 more
gap copies on rows −4 mod 6, distinct from the original rows 1 mod 6.
No trigger is forced on Black, and this is not an increase in guaranteed
full-plane density.
