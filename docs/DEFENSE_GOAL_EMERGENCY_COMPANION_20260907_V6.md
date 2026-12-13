# Quota-exhaustion emergency companion v6

This append-only companion is the short recovery entry point for the defense
research campaign.  It does not modify or supersede the SHA-bound v5 recovery
documents.  The authoritative current snapshot is
`certificates/defense-goal-runtime-v1/autonomous-continuity-deployment-20260906-v6.json`,
which binds this file by SHA-256.

If the Codex weekly quota reaches zero, the detached operating-system jobs keep
running without another model turn.  On amax77 they remain restricted to
`/home/amax/xzq`, nice 19, guarded idle CPU allocations, at least 128 GiB
MemAvailable, at least 100 GiB free disk, and the hard compute cutoff
2026-09-06 22:08 UTC.  Existing checkpoint and result paths are append-only.

The local read-only watcher is the recovery bridge.  It polls amax77 every 180
seconds, stores content-addressed metadata blobs and exclusive snapshots below
`certificates/defense-goal-runtime-v1/amax77-readonly-recovery-v1/live-run-v1`,
stops polling by 22:18:30 UTC, and writes `final-manifest.json` by 22:20 UTC.
It performs no remote mutation.  After quota reset, verify the local and remote
v6 snapshot hashes, then start from that final manifest and cold-audit any new
terminal result before promoting it.

At the v6 observation, the paired full-union frontier had progressed through
671, 679, 1410, and 1419 forcing types to 6 structural survivors and 55 UNSAT
cases; another exact-24 refinement cycle was being assembled.  These SAT cases
are structural survivors, not LocalGame safety proofs.  Width-11 uniform-upper
is formally accepted as unsafe only for that fixed periodic local family.
Compact-strip r29/r30 both ended `unknown_memory_limit`.  The full-404 cold
audit, full-785 domain repair, novel-triple rolling audit, compact r25-r28, and
four-domain rollover streams all have durable checkpoints or independent
acceptance records named in the v6 JSON.

Recovery must treat every field marked `provisional` as an observation rather
than a terminal result.  A missing PID after reset is not evidence of failure:
use the bound process start ticks, events, lifecycle files, summaries, hashes,
and the watcher final manifest to determine the terminal state.
