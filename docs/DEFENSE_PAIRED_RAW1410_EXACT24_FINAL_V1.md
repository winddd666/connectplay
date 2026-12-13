# Paired exact24 feedback closes the raw1410 survivors

The paired 1410-type structural screen had nine fresh SAT models.  A complete
feedback loop now closes all nine: exact `LocalGame(24)` supplied a concrete
attacker strategy for every fresh model, each minimized attack core and all of
its one-target deletion defenses were independently replayed, and every new
incidence type was added to the full structural solver before the next model
was accepted.

Cycles 1 through 17 added 37 distinct types, producing a 1447-type library.
The last survivor, shape 864 / HNF `(4,0,3)` / axis-1, became UNSAT at cycle 17.
The final 38-clause derivation and the complete-library scan were cold-audited.
The exact side replayed 4,078 attacker states and 337 single-deletion defender
certificates across 37 models.  There were no top-level unknown or safe exact
results.

The final anchors are:

- library `e0c2246c33c33642bf04e28d3fba298c4ce3e1517cea51d29998a6933b0a9ba7`
- job `9c9a09313b03f5f7746e1ca6beb3a59ad3ac3d77515cefbfabef0e0d3a3ff847`
- solver summary `f487c52fcc1d5826fc35d92e73d8b36d93aab9f85fa8cb9b0ed96ad741b29f51`
- independent audit `cef539f408df961b52354dc7d5998ab8d3707aed09fce3e3228234092d9d65db`

The resulting paired frontier is 0 SAT / 61 UNSAT.  The proof-dependency split
is 33 UNSAT derivations without `new404` clauses and 28 derivations that contain
at least one `new404` clause. The separate full404 audit and independent final
acceptance have now passed and bind the same new404 manifest and catalog used by
this closure. The 28 dependent derivations are therefore accepted structural
UNSAT, giving an accepted 0 SAT / 61 UNSAT paired structural frontier.

The full404 audit SHA-256 is
`e388a33f0f3af65315bdebbcbfb24e5647abd32bb3448d3b4ac0b17f819391e6`;
the independent final acceptance SHA-256 is
`a18e81822cdd951b21c51192e9cd3ed7c89cf8a90917059dafd6702133197341`;
the promotion collection SHA-256 is
`f79d39a2e450ef6ca5dbb9cbe497f4130299eb3ca760525af636d2e17efbec17`.
This closes the audited structural branch. It is not an exact LocalGame defense,
a global G7 defense, or a proof that G7 is impossible.

The final immutable record and collection are under
`certificates/defense-paired-safe-transport-v1/raw1410-fresh-exact24-v1/` in
`final1447-r1/` and `sealed-collection-final1447-r1/`.
