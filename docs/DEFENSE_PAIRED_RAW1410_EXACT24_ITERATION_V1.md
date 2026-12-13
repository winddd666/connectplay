# Paired raw1410 fresh-model exact24 iteration

The paired 1410-type closure left nine fresh structural SAT models.  We used
each fresh model as an exact 24-cell `LocalGame` candidate, extracted an actual
attacker strategy when unsafe, minimized the target family, cold-replayed the
attacker tree and every single-deletion defender tree, then inserted the new
incidence types into the full library and solved the surviving structural cases
again.

Nine exact/feedback rounds added 29 distinct types and grew the full library to
1439.  Eight of the nine starting cases are now structurally UNSAT.  Shape 864,
HNF `(4,0,3)`, axis-1 remains the only SAT case.  The current model has 38 stored
targets and 26 inclusion-minimal targets, but an independently replayed
13-target attack core defeats it in the exact24 game.  Thus this is a remaining
type-discovery problem rather than evidence of a defender strategy.

All 29 exact runs finished `exact24_unsafe`; none finished `UNKNOWN` or
`exact24_safe`.  The audits replayed 3,265 attack-DAG states, 263 one-target
deletion defenses, and four malformed-certificate mutations per model.  The
current deterministic minimizer has begun adding roughly one new type per
round for shape 864.  Twelve certificate-prune deletion orders all converged to
the same cycle-9 incidence type.  A pure-greedy alternative route was stopped
after its first atomic checkpoint because several deletions reached
`unknown_limit`; that incomplete checkpoint is excluded from the library.

The durable evidence, progression hashes, tool hashes, incomplete-branch labels,
and resume argv are collected under
`certificates/defense-paired-safe-transport-v1/raw1410-fresh-exact24-v1/`.
The root `README.md` is the human recovery guide and
`sealed-collection-cycle09-r1/manifest.json` is the machine-readable binding.

The strongest justified claim is limited to this paired 1410-derived branch:
29 fresh structural models are exact24-unsafe and eight of the nine original
SAT cases are excluded by the accumulated 1439-type library.  Shape 864 still
requires further type discovery or a different exact search/minimization order.
The inherited `new404` dependency boundary remains separate.

