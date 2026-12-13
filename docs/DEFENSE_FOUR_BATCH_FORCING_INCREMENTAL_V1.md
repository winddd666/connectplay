# Four-batch forcing incremental screen

This branch asks whether each surviving paired, triple, or exact-UNKNOWN four-tile
case can still avoid the independently audited 518-type forcing library. An
`incremental_unsat` result excludes that prior defense candidate; an
`incremental_sat` result preserves a concrete surviving model. Unfinished work
remains UNKNOWN.

## Audited base and pre-midnight checkpoints

The 518-type forcing library passed a 518/518 cold audit. Its audit SHA-256 is
`257763d7abdfbe068661a550e1e4c99bf17df64b35a07ccc21b21ca9f9674e4b`.

The original r4 checkpoint completed 159/959 cases with no lifecycle failure:
paired 11 SAT and 18 UNSAT; triple 113 SAT and 17 UNSAT. All 159 results passed
an independent cold reconstruction of 123,783 new clauses. The final summary
SHA-256 is `e8b53419017200fd67978e2fa7593c3c6ebd45b7da575bf95de58a85fa743534`;
the audit SHA-256 is
`ff456c07412d5a9299e1e2678e54993acc7110c81147ae09750d8c621ffabfc4`.

The corrected r7 high-rank tail completed eight four-domain cases, all SAT,
with no lifecycle failure. All eight passed a 13,208-clause independent cold
audit. The summary SHA-256 is
`1bcb4c276dffb75cef9b8a2a32b9a0e810a474e262f2b844affca9a1f62c128d`;
the audit SHA-256 is
`528f7a7c8e49de9b2e03a167e58c5a28e795d11e87eba15c0b257654a5543558`.

The stale diagnostic-selection defect affected only the first attempted
four-domain reconstruction. It did not affect paired/triple results or the
84/152/159 cold audits. A complete diagnostic found 58 stale stored selections
among 773 four tasks, while all 773 freshly reconstructed final solvers were
SAT and had no structural error. The aggregate diagnostic SHA-256 is
`85d366d383417086c71496e202dbb9848d1b84ab4c7d34b1b6052fdcf205bfa6`.

At the 2026-09-06 16:00 UTC boundary, autonomous checkpointing froze:

- r9: 149/800 complete, zero lifecycle failures; triple 15 SAT/12 UNSAT and
  four 12 SAT/110 UNSAT. Summary SHA-256
  `6076202a0483c732c5f876e2242666ae0f5060ec8bebbb978106869368cf2b1c`;
  archive SHA-256
  `cac1f9f1890cbc005aeec26dff631a2bf15946b9e83becc5adb80dfc9297b0e2`.
- r10: 2/378 complete, zero lifecycle failures; rank 890 and 891 were SAT.
  Summary SHA-256
  `e022ff875fa747a837a46d3b340dca5b1f4542aad25f456984d63659a205bb0c`;
  archive SHA-256
  `e589dffedf7f0ff3e297ada25a8c455295e08866b18ec1ce4c411ad2346118e4`.

The observed yield justified a static rank partition. The low-rank r9 stream
owns rank at most 749 in ascending order. The r10 stream owns rank at least 750
in ascending order. A synthetic checkpoint/resume test produced 623 low-rank
and 142 high-rank unfinished tasks with empty intersection; the already
completed ranks 892 through 899 close the full 773-task four-domain set.

## Failed first rollover and recovery

The 16:00 UTC checkpoint and partition jobs were valid, but the first generated
source bundles omitted Z3. Remote builders carried Z3 at `vendor/z3`, while the
freezer only searched `.venv/lib/python3.12/site-packages/z3`. Both generated
workers exited immediately with `ModuleNotFoundError: No module named 'z3'` and
wrote zero lifecycle records. Their source, run, launch record, traceback, and
deployment records remain intact.

The recovery made four changes: the freezer falls back to `ROOT/vendor/z3`;
the launcher rejects a child that exits within two seconds; the controller
detects any later early exit and rejects an unfinished checkpoint; and the
controller accepts a nonempty idle subset of its fixed core partition. Each
frozen recovery package ships 39 Z3 vendor files, and direct remote imports from
both recovery source trees returned Z3 4.16.0. Both recovery workers survived
startup and wrote complete SAT lifecycles whose proof hashes match the copied
proof bytes: r9 rank 235 has lifecycle SHA-256
`682118ffd2feb4432a3febaf90afcc9440b725c1545deceb9b84e7e5ed4ce792`
and proof SHA-256
`879eb1ef0b95009c69eb178ee5e87d19d10494b31fac78d50810f03945c7a708`;
r10 rank 750 has lifecycle SHA-256
`db0df5a7250383a20ff4a318c946c534d0012e81fe203dfd93d85e92f8584ff7`
and proof SHA-256
`5a2a4f22d7f1a3dfc0a71ea64614b4e4862de120fdcdc76aa1ae342573e680b4`.

The original acceptance remains immutable at
`certificates/defense-four-batch-forcing-incremental-v1/autonomous-controller-recovery-g01-v1/acceptance.json`,
SHA-256 `4df94988b7cf5965cfb95ba3888fbb32c355f4a41d0d176b18cda2f7113e0857`.
The complete superseding acceptance is
`certificates/defense-four-batch-forcing-incremental-v1/autonomous-controller-recovery-g01-v2/acceptance.json`,
SHA-256 `419ea639279bd28d295b18c0b764ce21c3e31637f4e0dc89b5517e52b09c3093`.
It binds both failed packages, both recovery packages, both copied failure
traces, both first lifecycle/proof pairs, the vendored-Z3 import records,
controller-v3 processes and events, resource guards, and stop times.

## Second rollover correction and autonomous continuation

At the 17:00 UTC boundary, both v3 controllers froze valid checkpoints and
then stopped. Each worker had exited at the intended 16:59 soft stop, but the
controller compared disappearance only with the 17:00 hard stop and reported
`immutable run exited early with unfinished tasks`. The r9 checkpoint contains
five completed cases and 496 unfinished cases; r10 contains five completed and
135 unfinished cases. All ten completed cases were removed from the new jobs.

The v2 rollover implementation gives each compute window a durable supervisor.
It writes a new exit record containing supervisor and runner PID start tokens,
the runner return code, reason, job hash, source and output bindings, and recent
resource observations. An unfinished `time_window_elapsed` or resource-guard
exit is resumable, while an unfinished natural `worker_exited` is rejected. A
live remote synthetic timeout produced reason `time_window_elapsed` and return
code -15; a deliberate process failure produced `worker_exited` and return code
7. The controller classifier accepted only the first. PID-token tampering was
also rejected.

Current replacement controller processes are detached from Codex and have
PPID 1:

- r9 controller PID 2590683 and supervisor PID 2590541 on physical core 1,
  watching SMT sibling 33, with events at
  `/home/amax/xzq/connectplay-four-batch-incremental-autocontroller-v4-20260906-r9/events.jsonl`;
- r10 controller PID 2590747 and supervisor PID 2590611 on physical core 14,
  watching SMT sibling 46, with events at
  `/home/amax/xzq/connectplay-four-batch-incremental-autocontroller-v4-20260906-r10/events.jsonl`.

The rollout acceptance is
`certificates/defense-four-batch-forcing-incremental-v1/autonomous-controller-rollover-fix-v1/acceptance.json`.
The first replacement result, r9 rank 247, is independently cold-replayed as
`incremental_unsat` after 1,450 separation rounds and 2,376 new clauses. Its
proof SHA-256 is
`0c561b5a45494b56c9befc62e266fd95214599c74fca096a4e844a86abc73480`;
the cold-audit record SHA-256 is
`6293d025f3b33f0d2653849da204516d98f817c997dc7d33baeb473ad6c530f1`.

Each generation freezes a new checkpoint and deterministic archive, derives a
new job bound to its parent job and checkpoint SHA-256, freezes and verifies a
new source manifest, and launches into a new run path. Existing paths cause a
hard failure; nothing is overwritten or deleted. Launches use only a currently
idle subset of physical cores `{1,5,6,9}` for r9 or `{8,14}` for r10, check both
SMT threads for five seconds, run at nice 19, cap each process address space at
4 GiB, require 128 GiB MemAvailable and 100 GiB free disk, and stop on any
identity or resource mismatch. The supervisor rechecks memory, disk, and the
selected SMT sibling throughout every window.

Hourly solver hard stops are 17:00 through 22:00 UTC. The final short solver
window hard-stops at 22:03 UTC, leaving five minutes for the final checkpoint,
hashes, and complete controller exit before the 22:08 UTC authorization limit.

The current interpretation is scheduling evidence rather than an overall
population estimate. Paired exclusions are 18/29 (62.1%), triple exclusions
are 29/157 (18.5%), low-rank four exclusions at the midnight checkpoint are
110/122 (90.2%), while the ten completed high-rank cases were all SAT. The
518-type library is therefore productive on low and middle ranks. Persistent
high-rank SAT survivors are better candidates for enlarging the forcing library
than for spending more time on the same fixed library.
