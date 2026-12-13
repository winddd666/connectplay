# Exact bounds including every static pairing

Both g0 and g1 have independently checked upper bounds of **176/192 = 11/12**
for the frozen **11,017-column** family and **all static pairings inside each
actual 24-cell block**. This family contains 297 declared policies, the earlier
6,688 finite transported abilities, and 4,032 additional explicit target
families transported from the 93, 95, 96 and u2-90 sources. The first guarded
batch and subsequent immutable extensions are retained below.

This excludes a strict improvement within that family on these two tilings.
It is not a bound on every possible dynamic local strategy and is not a new
global defense construction. The root's separate column-generation and local
game searches can use these exact witnesses to identify missing dynamic
abilities.

## Mechanism and independent checks

The construction in `STATIC_PAIRING_LP_RELAXATION.md` adds a fractional matching
relaxation for each actual physical block. Each distinct real line has separate
`a_l,b_l` variables, each of 24 cells has `u_v`, and every one of the 276 unordered
pairs has its own exact inequality. Periodic `q` weights are reused with full
real-line multiplicity; they do not merge real lines into one capacity unit.
The per-line OR cap prevents two pairs inside one four-cell intersection from
being counted as two lines.

`src/connectplay/static_pairing_lp_highs.py` assembles an untrusted floating LP.
Rational recovery reconstructs nonnegative `q,b,u`, takes the least legal `a`,
repairs every deficient pair inequality, and recomputes each kind maximum from
all declared physical abilities and the local dual. The floating objective and
floating kind maxima are never used as certificates.

`src/connectplay/static_pairing_lp.py` independently checks all inequalities
with `Fraction`. `tools/verify_static_pairing_lp.py` first reconstructs complete
physical lines by point-anchored starts, compares every mask and periodic
residue, and recomputes all policy footprints by collinearity intervals. Its
geometry algorithm differs from the preparation's bounding-box enumeration.
Each geometry checks 13,964 actual policy footprints, two sets of 198 actual
line constraints, two sets of 276 pair constraints, and 48 cell variables.

Ten local controls passed in 3.55 seconds:

- All 2,048 binary weight families on all four-cell intersections, each against
  all three perfect matchings.
- 96 rational six-cell weight families, each against all 15 perfect matchings.
- A fractional triangle attaining 3/2 while integral matchings attain only 1.
- Four-cell line-OR double-count rejection and distinct actual lines sharing
  one periodic residue.
- Mutated identities, omitted variables, insufficient local bounds, false
  declared-policy maxima, and nonfinite floating proposals.
- Both real 25-residue controls with complete static pairings scoring 12; a
  proposed universal 5/4 bound is explicitly rejected.
- Actual HiGHS controls checked independently with exact rational arithmetic.

Logs and JUnit records are under
`certificates/defense-static-pairing-lp-v1/`, and all exercised source is frozen
in the deployment archive. Ruff passed on the implementation and tests.

## Bounded execution and lifecycle

The first `deployment-v1` was preserved after an import-only failure: the SciPy
environment is Python 3.11, whereas the current rules module contains two
Python 3.12 `type` aliases. Neither geometry reached an LP solve. The guardian
exited successfully with no remaining members. The complete failed logs remain
available; this failure has no mathematical meaning.

`deployment-v2` uses the already executed compatible rules snapshot, which
differs only in those two alias declarations. All 19 Python source files were
compiled with the actual server interpreter inside the guardian, and a real
fractional-triangle LP returned the exactly checked 3/2 control before the
actual geometries ran. The original v1 source and inputs were not modified.

| Item | Final v2 evidence |
| --- | --- |
| Remote root | `/home/amax/xzq/connectplay-static-pairing-lp-v2-20260906` |
| Supervisor / guarded session | 166812 / 166813 |
| CPUs | 32, 33; independently observed 0% busy before allocation; nice 19 |
| Start | 2026-09-06 06:26:34 Beijing |
| Configured hard deadline | 06:41:34 Beijing, earlier than 08:30 |
| Memory / resource floors | 16 GiB virtual per process; 64 GiB available RAM and 8 GiB disk floors |
| Runtime | 14.14 seconds, exit 0, successful, remaining members 0 |
| Source archive | `571bf9912be433949fe6977ddb78b5cf715bb226934a5701f9dc689f36e59ef6` |
| Source manifest | `de2fac9adc7c2fd8015421194a41118cdd3b304e4b85ed253764bace07990543` |

All 75 manifest-listed source/input files were rehashed after termination, and
an independent `/proc` session scan found no live batch processes. The archive
contains 76 files including the manifest. No files were deleted, no existing
environment was changed, and no GPU was used.

## Results and cold verification

The frozen first input has 294 declared sources (293 plus the 93 source) and
6,688 additional literal abilities, for 6,982 columns before geometric
deduplication. Each kind has 2,092 distinct actual footprints. Treating the
additional literal abilities as a superset only relaxes an upper bound; their
local-game safety is not assumed by this LP proof.

| Geometry | Numerical solve | Exact recovery | Upper bound | Original result SHA256 |
| --- | ---: | ---: | --- | --- |
| g0 | 0.384 s | 10.713 s | 176 | `ce32073f26cb036a4baf1959d11f5980404ddcedb647e824e58b15de334a3f93` |
| g1 | 0.368 s | 9.762 s | 176 | `9bee447faf059b520b2086dde03b8f275bcdd00122720f8af9a88a00981d9537` |

The final rational weights have denominators up to 146,382 on g0 and 42,303 on
g1. Smaller-denominator recovery attempts remain saved as legal looser bounds.
No near-equality tolerance is used to label the final bound 176.

Both results passed a fresh server subprocess and a subsequent fresh local
process. Local cold reports are:

- `deployment-v2/cold-verification-000.json`,
  `7020f451ba3e3ea5f203047accb48a8501d69e2819eb44560f1c8a5f1a75786c`.
- `deployment-v2/cold-verification-001.json`,
  `318c278f1620adf3dfd047bfc0b0ad0f6bc8afe0811b985ae796c1c7afb51174`.

The small terminal collection is 19,074 bytes compressed, SHA256
`d91ca36d3351547d8da49ca38978abcd71a73cbc69817cf36ac3a28941d3ebf1`.
All full local-game proof pools remain in their original release locations;
this upper-bound batch does not require another copy of them.

## Adding the 95 source without another solve

`tools/extend_static_pairing_bound.py` binds the new full pool bytes, its
certificate semantic identity and existing complete verification release. It
then recomputes all actual footprints and checks the unchanged exact dual
against the added policy. Both geometries remain at 176. The check took 2.58
seconds and ran no LP or new local-game search.

The new 6,983-column inputs and exact result certificates are in
`extended-with95-v1/`. They include 295 declared policies, 6,688 literal
abilities, and all static pairings, so they also include the two concrete
static pairing releases supplied to the root's column-generation line.

- Summary SHA256:
  `745d4ef23b98da6508bd0679c9b5cc3ff385400e3e8a6c5e7a24fd683711a37a`.
- g0 result:
  `a6617bd9f9195bd8c1cde55be1b022bcedfea8c132928c9efb66a753f4231429`.
- g1 result:
  `c6a8bc6c3f8dfea217946750b6f5e8013c00122519c2b795a582f9b5e7285763`.

Further dynamic strategies, additional geometries, or further label images
need explicit additional checks. A failed extension check would identify an
uncovered column, not prove a better global defense.

## Frozen 297-policy and 11,017-column rounds

`round297-v1/` adds the original 95, 96 and u2-90 releases to the first
294-policy input. All three complete source pools, semantic certificate
identities and earlier full replay bindings were checked. The unchanged g0
dual remains valid. The unchanged g1 dual is rejected: the new 96 source's
kind-1 score is `258385/14101`, exceeding its old bound `254043/14101`.
This rejection is retained and has no positive global-defense interpretation.
A new g1 numerical proposal and exact replay restore the bound 176 in 11.69 s.

The root then independently transported those four new sources through the
1,152 explanatory label mappings. The 4,608 source/mapping aliases give 4,032
distinct target families, four of which already occur literally in the parent
input. The exact source file is
`defense-rational-transport-pricing-v1/g0-round297-v1/scores.json.gz`, SHA256
`893f704e675abbe10bec0c76d9171a1e47ff3b508309046072fff1dc55702397`.

`round11017-v1/` keeps all original columns and all 4,032 literal additions;
duplicate physical footprints are removed only from repeated LP inequalities.
Each kind has 2,729 distinct actual footprints. Each geometry independently
reconstructs 22,034 physical policy sets, preserving all 198 real lines per kind.
The two bounded local processes used CPU 0 and CPU 1, with a 119-second process
limit and 60-second numerical proposal limit. They finished in 14.89 and 14.59
seconds; no new server batch was needed.

| Geometry | Exact U | True q LCM | Strict integer pricing thresholds | Result SHA256 |
| --- | --- | ---: | --- | --- |
| g0 | 176 | 96,000 | 1,558,075 / 1,552,105 | `b230838e067e5f2763ca1a65555db3ff9ff4ca0ccb3b7513665653a9877ba50d` |
| g1 | 176 | 5,998 | 97,812 / 97,614 | `a3c380ff078c13557a5fa75e85f28f8338314ebc52b2305568b896460607a7e3` |

For both kinds of both geometries, the exact declared-library maximum equals
the matching relaxation bound. Thus these thresholds cannot be met by another
static pairing contained in that same actual block. Cross-block matchings and
arbitrary dynamic strategies are outside this statement.

Fresh separate processes verified the exact dual and the independent physical
geometry. Ordinary periodic pricing wrappers are in
`round11017-v1/geometry-{000,001}/solved-v1/periodic-bound.json`:

- g0 SHA256 `7df55ca42108d8b1802446ed7efca40523a0f92a378dae4a868ff83418bf0bbd`.
- g1 SHA256 `c40a0bc44e4894900d18970a80326bdaef3c85fe3aec89ad8331f69d927ba969`.

Each wrapper binds the complete extended problem and result bytes, includes
the full exact and physical verification reports, and separately reports the
declared maximum and all-static relaxation bound. The frozen source manifest
is `e5dfb3aaddea99fde8d288a36c066168834264f72e43e60aaedf43fc58c41a66`.

An independent agent audited the underlying extended LP theorem, source
identities, all physical masks and exact constraints. Its separate QF_LRA
primal controls returned UNSAT for all nine proposed violations. See
`defense-static-pairing-lp-independent-v1/completed-v1/audit.json`, SHA256
`314f305b60e72862aca8b2a6d297ceaa3168ff9787665ce100d41e61099dfd23`;
that audit's explicit data snapshot predates the final 11,017-column round.

The small-common-denominator proposal module is separately preserved in
`grid-control-v1/`. Six four-cell controls passed, including fractional local
duals with integer q. No real-geometry grid/MIP search ran: priority shifted to
including new transported abilities before improving the weight denominator.

The later arbitrary-label short search finds a further genuine local column
above the g1 kind-1 bound. It is outside the frozen 11,017 family; see
`DEFENSE_ARBITRARY_LABEL_PRICING_V1.md`. This does not invalidate the bound's
stated finite-family scope, and it motivates the root's next LP/pricing loop.

## Secondary objective and subsequent 11,020-family scope

The independent arbitrary-label audit found that the short loop's third
numerical optimum 176 recovered only a slightly larger exact bound, followed
by eight failed native integer parses. Those failures were not exclusions.
The existing bounded `propose_secondary` frontend was then exercised on the
real g1 input: minimizing the total weight on the proposed `U <= 176` face
gave an exact 176 certificate with q denominator 270. This remained an
untrusted numerical proposal until complete Fraction recovery and replay.

After another safe transported family was discovered, both g0 and g1 were
recomputed on the identical ordered 11,020-family universe. Exact bounds remain
176; the q denominators are 180 and 270 respectively. Every local finite maximum
and all-static bound equals `242/15`. The original source, problems and wrappers
are immutable under
`defense-arbitrary-label-loop-independent-v1/final11020-v1/`.
The later working finalizer received formatting changes; its original executed
version remains in both geometry-specific source snapshots.

A separate cold audit reconstructed all 44,080 actual family signatures across
the two geometries, checked both exact extended duals and their compatible
pricing wrappers, and bound all three new portable component proofs to their
completed full replays. The report SHA256 is
`367cd125e483648cda2f1fcebe472bd7db17ff6028d6611ddefd0bd9f2efe9aa`.

One final bounded label probe found two additional safe families beyond those
11,020 columns. They exceed g0 kind 0 and g1 kind 1 respectively; this does not
invalidate the finite scope of the locked bounds. No claim of closure under
all label permutations is made. Their ordinary full proofs and projections
onto actual-intersection candidate masks are described in
`DEFENSE_ARBITRARY_LABEL_PRICING_V1.md`.

The subsequent exact shared manifest `round11026-v2/extra6.json.gz` adds two
fully replayed component transports and four fully replayed native adaptive
policies in one fixed order. Its SHA256 is
`5a0d23e04cb394f411ed10c058ff982fe0825d5e478106dd46c5f432d72ebea9`.
Both extended LPs still certify 176 after these additions. Secondary proposal
times are 14.13 and 13.28 seconds; separate physical and Fraction cold replays
take 0.67 and 0.69 seconds. The q denominators are now 135 and 90, and each
kind's finite maximum and static matching relaxation bound remain `242/15`.
The two geometry-specific problems, source snapshots, ordinary wrappers and
fresh cold records are frozen under
`defense-arbitrary-label-loop-independent-v1/round11026-v2/`.
