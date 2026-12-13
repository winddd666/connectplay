# Uniform corner compact pairing search

This route solves the fixed width-by-four strip target family with both
two-cell corner targets assigned to the upper side of every tile. It is a
different local game from the alternating diagonal A/B family. In particular,
the width-11 diagonal exclusion does not settle width-11 uniform upper.

The search uses the accepted compact-bytes DFPN native binary, SHA256
`2767ee091a7cfbe91aa7060ddd30d93a7390041c4493f6fb8de45db25ba6be82`,
and source SHA256
`28a8cf1de27e9431df05f2997c36653df453f9b7e990e3c234133d147b38acc7`.
The wrapper is `tools/solve_strip_corner_pairing.py`; its native request is
the even board size, state budget, certificate flag 2, target count, and
the explicit target masks. Pairing budget and ordering seed are passed in
the accepted environment protocol.

## Proof meaning

The local board has an even number of cells. A safe local strategy can be
used independently in each tile: after each Maker move, Breaker replies in
the same tile. A reply is available because the tile had even occupancy
before that Maker move. Every physical seven-line contains a translated
local target, so preventing all local targets prevents every global seven.
The wrapper sets `full_g7_defense` only after both geometric coverage and an
independent residual proof replay succeed.

An unsafe certificate excludes only this fixed local game. It does not
prove an unrestricted global attack. Every time, state, or memory limit is
inconclusive. Search counters and nonzero DFPN numbers are not certificates.

## Independent control acceptance

The fresh width-9 upper control reached `unsafe` at 891,283 native states.
The complete decompressed native JSON is identical to the older portfolio
v2 width-9 upper, pairing-budget-32, seed-8 control. A separate cold replay
checked all 2,769 reached residual states, including all opponent moves.

An additional coverage checker groups explicit physical seven-line cells
by tile using `divmod`, then checks target containment within each part.
It does not reuse the production checker's witnesses. It checked widths
4 through 16, including negative-coordinate translations; width 11 covered
1,584 representative lines in the expanded test region.

Eight intentional corruptions were rejected: missing root choice, duplicate
choice, unavailable move, changed proof side, changed targets, changed
board size, an attack claiming a safe pairing leaf, and missing physical
targets. The cold auditor also checks initial/final configuration identity,
native artifact hashes, reported statistics, and correct safe/unsafe/unknown
classification.

Artifacts under `certificates/defense-strip-corner-pairing-v1/`:

- `wrapper-independent-acceptance-v2.json`, SHA256
  `7a4577f7e61ad19b5a6b9d3a036956d6d3ee5a4dfea6fd10a5641586d239052b`.
- `width09-upper-cold-audit-v2.json`, SHA256
  `56ad28d77e821b97aa00a58c3fa4d418a8e7da93dc27224a8af977c74626a2a3`.
- `tools/audit_strip_corner_pairing_case.py`, SHA256
  `37e1486b7fe01397a8e433e0da850167e060a02c76f2fdc796eeb5b7cc14b4f9`.

The earlier v1 records remain preserved; v2 only incorporates an auditor
style cleanup and fresh control replay. The auditor passes Ruff.

## Frozen deployment acceptance

The first guard-reviewed package was `deployment-amax77-r5`. Revisions r1 through r4
remain preserved and were not deployed. Review added ongoing SMT contention
detection, removed Python `preexec_fn` from threaded process launches,
bounded all termination grace periods by the hard deadline, and ensured a
monitoring exception clears its owned process group before unregistering it.
The summary requires every process group to have been cleared.

The six width-11 cases use pairing budgets 0/32 and ordering seeds 0/1/8,
each capped at one billion states and 19,800 native seconds. All run at
nice 19 on distinct initially idle physical cores. The runner samples both
SMT siblings before launch; two consecutive runtime sibling samples above
20% make that lane yield. Actual amax77 sysfs topology confirmed the
candidate cores' sibling mapping. Address space is capped at 160 GiB per
case, with global MemAvailable and disk floors of 128 GiB and 100 GiB.
The frozen runner restricts host identity and source/output/temporary paths
to amax77 under `/home/amax/xzq`, stops softly at 22:03 UTC, and kills by
the 22:08 UTC deadline. Result paths are exclusively created or appended;
no deletion commands are present.

`deployment-r5-prelaunch-acceptance-v1.json` has SHA256
`c069157a2b6c2dc5af55c928bbf8f7304ce7bf2614230eee00e5fff9ac0dcc6b`.
It binds archive
`c7fc2ad8f3a60db2212b8655c7b544906e10c525706cada2029793e3419c9fc6`,
source manifest
`8e159124e24bf82510c8296eb3d12c76ec22dddebb860134d75d341bc4831512`,
and runner
`b7f1fd313607609bdb17dff576c75ecab78b6e38daf0c0794f316e131c0f184c`.
Every archived file matches the frozen source. A real owned subprocess
ignoring SIGTERM was killed in 0.201 seconds when its 30-second requested
grace was bounded by a 0.2-second hard deadline; its group was absent after
termination. This acceptance precedes remote launch observation.

The first remote r5 launch failed during the width-9 control's Python
imports, before native search started: `wide_residual` imports
`block_native`, which imports `block_search`, whose top-level `z3` dependency
was absent from the frozen runtime. The controller exited and its owned
control process group was cleared. This is a deployment failure, with no
mathematical outcome. The original package and remote output remain intact.
`remote-r5-failure-observation-v1.json` preserves all four root artifacts,
including traceback and lifecycle, and has SHA256
`f84ea28a10ebe252c430f037071f85ade9a3b1db138195cf1e81ceb3b8eedcad`.
A replacement package must bind the dependency closure and pass an import
check in the exact remote environment before its control and long runs.

The replacement `deployment-amax77-r6` freezes the Z3 Python package and
native library under `vendor`, adds that directory to both runtime and
control `PYTHONPATH`, and records a mandatory exact-environment import test
before starting the control. The test must exit zero and report Z3 4.16.0.
The mathematical wrapper, native binary, matrix, and tested deadline/group
cleanup functions are unchanged. All manifest and archived file hashes
were independently compared.
`deployment-r6-prelaunch-acceptance-v1.json` has SHA256
`2df2dfdb3a2773335d749409b39aef9f12f8261bad876d12347a35e90c50ee7e`;
it binds archive
`d664a36d31e4035905c58e703f5a2a5547147e8e4c968a6d4ede52cce3875c44`,
manifest
`085ca60674286befcb726fc045cf1822b3dd6aaefa4d033fc5106d6481f46581`,
and runner
`77646776d605fe4f05c65765c61d7f02737ea32f6982bbeb025842d3ca999354`.

The real r6 remote runtime import succeeded, and its width-9 control
completed with exit zero and a cleared process group. Its copied artifacts
were independently cold-replayed: 891,283 native states, 2,769 replay states,
and 1,296 explicit physical coverage lines.
`remote-r6-control-cold-audit-v1.json` has SHA256
`c6730ea1b8066a91b6c9b82c9aebef447f7ffd6e6dc340107172a7ced207d80a`.
The subsequent six-lane launch was safely refused because fewer than six
candidate physical cores had both siblings idle. No width-11 searches
started in that attempt; this is a resource-preflight refusal, not a
mathematical result or a recurrence of the dependency failure.

The subsequent `deployment-amax77-r7` reduces the matrix to one width-11
upper trajectory, pairing budget 32 and seed 8. This requires only one
idle physical core; all earlier limits and runtime guards remain in force.
The independent archive/manifest comparison found only the intended matrix
change and the runner's expected configuration count changing from six to
one. Native, geometry, replay, dependencies, and guard code are unchanged.
`deployment-r7-prelaunch-acceptance-v1.json` has SHA256
`3e34f85c8fddd77d478fd339de8f9332aa48702438cbb23c23d50db0b5201957`.

The r7 long case launched at 16:42:46 UTC on physical CPU 21, with SMT
sibling 53 idle. Independent observations at 16:43:52 and 16:44:26 UTC
confirmed controller 2585956 detached with PPID 1, wrapper 2585962 and native
2585963 alive in their own shared process group, nice 19, affinity CPU 21,
160 GiB address limit, and working directories under `/home/amax/xzq`.
The latter observation followed more than two SMT monitoring windows;
sibling 53 remained idle, and all remote manifest file hashes still matched.
The width-9 remote control was again independently replayed successfully.

- `remote-r7-control-cold-audit-v1.json`: SHA256
  `cac9980ceec95980017a25c8f67cc5704f11536c23abddb6544ebf9308d9f4d2`.
- `remote-r7-launch-acceptance-v1.json`: SHA256
  `313caa49c678264ccd10bc5094eebb25634bb3917ba3f3f35da2fa511b8cc5df`.

At the acceptance timestamp the width-11 case was still running, with no
terminal result. The result directory is
`/home/amax/xzq/connectplay-strip-corner-pairing-v1-20260906-run-r7/width11-upper-nodes032-seed008`.

## Width-11 r7 terminal exclusion

The single r7 trajectory subsequently completed at 17:10:59 UTC, well
before the 22:03 UTC soft deadline. It returned a checked `unsafe`
certificate after visiting 355,340,611 native states. The native search took
1,687.057 seconds; wrapper validation finished in 1,692.067 seconds, with a
reported peak RSS of 94,484 KiB. The result has SHA256
`aa890058221585b9b81ddbb0528fcfcfd71aa408763a3b2be407ae7b3bfa4a75`.

The complete compressed native output, SHA256
`16e07f9b8c82a47021c28d2589b452ca7bb49b6d33202a316e2803cb06911362`,
was copied read-only from amax77 into the new local
`remote-r7-terminal-unsafe-raw-v1` collection. Its attack certificate has
23,233 explicit residual choices and no attacker pairing leaves. A cold
audit decompressed the full native JSON, reconstructed the width-11 target
family, replayed all 24,776 reached certificate states, and independently
checked 1,584 explicit physical seven-lines. The replay explores every
legal opponent response at the corresponding states and rejects unreachable
certificate rows.

The terminal v2 audit also rehashed all 206 manifest entries and all 207
regular files in the deployment archive. The replay, geometry, and residual
normalization sources loaded by the audit have the same hashes as their
frozen deployment copies. It bound the initial config, final result, native
statistics, controller events, per-case lifecycle, batch summary, and the
earlier prelaunch, launch, and width-9 control acceptances. The controller
reported exit zero with finish reason `completed`, reaped its direct child,
and cleared the process group. A subsequent read-only `/proc` observation
found the controller, wrapper, and native PIDs absent.

Seven intentional changes were rejected: pairing budget in the initial
config, terminal result status, native visited-state count, lifecycle finish
reason, lifecycle result hash, terminal-event result hash, and the batch
process-group-clear flag.

New terminal artifacts:

- `remote-r7-terminal-collection-manifest-v1.json`, SHA256
  `01f81ceba9e9bdd910ff67d790a48bd88e8f4887bb1611d607a49ddccf91977e`;
- `remote-r7-width11-upper-cold-audit-v1.json`, SHA256
  `f17d5fb7bc2a6006cc55bdd1a625aa3c9babd1f17f15472b3e03c3132f003e46`;
- `remote-r7-width11-upper-frozen-source-cold-audit-v1.json`, SHA256
  `620175353d249d03e09df01224490e4436dc88ad5da241ca1440b47f9cf7da67`;
- `remote-r7-width11-upper-terminal-audit-v2.json`, SHA256
  `416d05ba083fe3d940dcb464e677d390771b74395cefb910542f02920552466f`;
- `remote-r7-width11-upper-terminal-audit-v4.json`, SHA256
  `d3d26aa34fd824018bf6546a24fe0aac83e246a5973c4ef74b1f1f13f218ba15`;
- `remote-r7-terminal-process-observation-v1.json`, SHA256
  `f4b6f9abfd413588603a1ad34bbbad43467ed315bc3e82155f62bb92e2a6f9ec`;
- `remote-r7-width11-upper-terminal-acceptance-v1.json`, SHA256
  `d8e37b3777e8cc162f8859b78287037c78cfca10fa3a40d8a10541f07920f3b1`;
- `remote-r7-width11-upper-terminal-acceptance-v2.json`, SHA256
  `d6e63c8e8de2aae4259b195735cbde69bbd901f1bc6dfc5f6b2cbd5ca8db69a9`;
- `remote-r7-width11-upper-terminal-acceptance-v3.json`, SHA256
  `5457994271c1ecf36d5dc6f2ac149fd406e0eb1133290c5fced717e0d81e550c`;
- `tools/audit_strip_corner_pairing_terminal_v2.py`, SHA256
  `20771e371d56cee86927b9a3168cf267b7b57a76d0222cdba138cf9b601690bd`.

The earlier terminal-auditor byte versions used for audit records v2 and v3
are preserved as `auditor-terminal-v2-source.txt` and
`auditor-terminal-v3-source.txt`. Acceptance v3 binds those historical
hashes and the final Ruff-clean auditor used for terminal audit v4.

The mathematical conclusion is deliberately narrow: the checked attack
certificate excludes the width-11, four-row, uniform-upper fixed periodic
local strategy. It is not an unrestricted global Maker strategy and does
not negate G7 defense. Together with the earlier width-11 alternating
diagonal exclusion, it removes two concrete width-11 periodic families,
while leaving other corner assignments, larger local states, nonperiodic
strategies, and adaptive global defenses open.

## Reflection classes and uniform-left closure

For an 11-by-4 rectangle, the partition-preserving Euclidean self-isometries
are the identity, horizontal and vertical reflections, and the half-turn.
An explicit mask-by-mask audit gives exactly two orbits:
`{upper, lower}` and `{left, right}`. Vertical reflection
`(x,y) -> (x,3-y)` transfers upper to lower, while horizontal reflection
`(x,y) -> (10-x,y)` transfers left to right. No such reflection maps upper
to left. The reflection audit has SHA256
`551f1f75c4cb6966fa05cb7d38a57d28f4147d2a776c070a884bb3ed41745550`;
its Ruff-clean auditor has SHA256
`f9057659725beb714d8bb53740817fdcf8719fe7dcf18be3d48529569836555f`.

The first reflection-inequivalent successor was therefore uniform left.
Fresh local width-7 and width-9 static-binary controls both returned checked
`unsafe` certificates. Their cold audits replayed 144 and 191 states and
independently covered 1,008 and 1,296 physical lines. The audit SHA256 values
are `1ede3062987798cccdf37d71e6563a461ced5047f18919638ba7522764ffae45`
and `1cae8084ba9fb1bd172a618eec313d0a394fbfc4c83b2db036adfcba903a2acc`.

The immutable `deployment-amax77-r8-left` package changed only the matrix
and guarded runner from the accepted r7 dependency closure. Its deterministic
archive and refreeze both have SHA256
`13a9bff833e1049b8c2d9ff0393d552e02fe8eda6f4aa5047ca573ede8151047`;
the manifest has SHA256
`b96b930af2b4fa1106de474d9527a3f936a1495414751961dd0e1b2ea5fc56a9`.
Prelaunch acceptance SHA256 is
`5ef99a31366e149549816ca3aa02eb21e50380a452fcb94ab589f35224d59eb7`.
The preferred physical CPU 21 was no longer free: a five-second sample found
it about 50% busy with an external training process. CPU 23 and sibling 55
were both at 0%, so the single lane used CPU 23 at nice 19. The launch record
also reported 518,368,665,600 bytes MemAvailable and 283,495,227,392 bytes
free on the authorized filesystem, above the 128 GiB and 100 GiB floors.

The remote width-11 left case completed in 0.366 seconds. It returned
`unsafe` after 463 native states; the embedded replay checked 241 states.
The copied native output has SHA256
`81b137ab97ec0afc83c847b0c51b1531a3670f77be3efbb37ba9e02e728e351b`.
A fresh cold replay again checked all 241 certificate states and independently
checked 1,584 physical lines. Its audit has SHA256
`ad4355f7f2636b032f064f678643a957cf980eb8409653f6bfae3eb43e9f218c`.
The controller's width-9 left control also cold-replayed successfully; its
audit has SHA256
`ba74d255cb6affaedad46bc4bbbfd07fe7876b4151d07731c20889320d2dc530`.
The full terminal lifecycle acceptance has SHA256
`00a6a9bb667a4ce3686fe09d935f83439d1e16b440f142da583e7a5462e5c5f4`.

Combining the direct upper and left exclusions with the reflection audit
excludes all four uniform corner assignments at width 11. The combined
closure record has SHA256
`86b759cfe9522cb50d6ebfb92090664b1e2ce52e19f68b0674e98203e55ba849`.
By itself this closes the four uniform choices; the next subsection combines
it with the diagonal class to treat every finite corner period.

## All finite corner periods at width 11

The nonuniform continuation first enumerated minimal exact-one-endpoint
assignments through period 2. Translation and horizontal/vertical reflection
reduction leaves two period-1 classes and five period-2 classes. Every saved
representative passed the explicit physical seven-line coverage check. The
period-2 corner-count distributions are one `0/4` class, one `1/3` class,
and three `2/2` classes. The immutable enumeration has SHA256
`8aecdaacf33b2a9f8041ecf349495a20efe3099a819cda0818565d764eb80979`.

There is no remaining period-2 local type worth another DFPN run. More
generally, a period of length `p` assigns one endpoint for each of two slopes
at each of `p` boundaries, hence has exactly `2p` corner incidences among
`p` blocks. Some block therefore has at least two corner targets. Every pair
of the four corner targets lies in one of three rectangle-reflection orbits:
horizontal, vertical, or diagonal. Checked width-11 `unsafe` certificates now
exist for one representative of all three orbits: upper, left, and diagonal A.
Adding corner targets only enlarges Maker's win condition; the audit also
checked this after minimal-target normalization by exact upward-closure
containment. Thus the block with at least two corners is unsafe, so a
blockwise-independent defense cannot exist for any finite exact-one-endpoint
corner period at width 11.

The combined counting, symmetry, target-monotonicity, physical-coverage, and
proof-binding audit has SHA256
`8b6a8a58e15e8322794c80df6acdd73c06370521947fd38b77ee723b006dd963`.
This stronger closure supersedes the preceding statement that nonuniform
corner periods remained open. Cross-block coupled replies, different target
choices or partitions, and unrestricted global defenses are still open.

## Cold audit command

For a completed width-11 upper run with pairing budget 32 and seed 8:

```sh
.venv/bin/python tools/audit_strip_corner_pairing_case.py \
  PATH_TO_CASE NEW_AUDIT_JSON \
  --width 11 --corner upper --seed 8 --pairing-nodes 32 \
  --max-states 1000000000 --seconds 19800
```

Adjust seed and pairing budget to the frozen case. Use a new audit output
path. The case audit verifies mathematical/artifact content; deployment and
process lifecycle acceptance is separate. No width-11 outcome is asserted
by the width-9 control.
