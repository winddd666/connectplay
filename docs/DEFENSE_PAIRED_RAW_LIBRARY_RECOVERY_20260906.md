# Paired raw-library recovery companion

Both local structural experiments have completed, and both independent audits
have completed. Their results do not depend on the research conversation staying
alive. This companion supplements the global recovery document without changing
earlier immutable authorization or deployment records.

This batch's intermediate 61-case paired frontier was **9 structural SAT / 52
structural UNSAT**. Thirty-two exclusions retained the completed old267 library
audit, while twenty used new404. The four newly excluded cases were shapes 810,
865, 1690, and 1648; each recorded UNSAT core contains a new404 clause. The later
exact24 feedback closed the nine survivors, and the separate full404 audit and
final acceptance also passed. The current accepted structural status is therefore
0 SAT / 61 UNSAT: 33 derivations do not use new404 and 28 do. This is not an exact
LocalGame defense or a global G7 result.

## Durable final collection

The sealed collection is local:

`certificates/defense-paired-safe-transport-v1/full-raw1410-refinement-v1/sealed-collection-v1/manifest.json`

Its SHA-256 is
`60f402f5a9dbf7a469b26555649e84725a3ecf2e8d1b4724291d0d6455b03eae`.
It binds 1,644 files, totaling 46,200,453 bytes, including all three experiment
directories, physical model geometry, both final audits, frozen tools, and all
43 original raw-attack source files. Each object is stored as `objects/<sha256>`.
The publisher fsynced each new object, linked it into its final name, and fsynced
the directory. Temporary hard-link names are deliberately preserved because
deletion was not authorized.

An independent byte audit verified all 1,644 entries and all 46,200,453 bytes.
The audit is `full-raw1410-refinement-v1/sealed-collection-independent-byte-audit-v1.json`,
SHA-256 `5f31e3aac8493e427d5b37faa176513d5c3fca812c0d23d2a251182d1e1e9d20`.

To recover, verify the manifest digest, then verify each object digest and byte
count. The original workspace path is recorded for every entry. Restore needed
files into a new directory if necessary; do not overwrite research evidence.
The original per-round files used exclusive creation; if an unfinished future
run ever leaves an incomplete individual file, carry only verified completed
records to a new output directory. The sealed completed collection is the
recovery authority for this finished batch.

## Exact results and identities

`full-union-raw24-refinement-v1` adds eight independently replayed raw 24-cell
attacks to old267+new404. It obtains 10 SAT / 3 UNSAT from 13 cases. Its final
summary SHA-256 is
`17fc65a00b24de507052fb09dda6313a1e8dab587582b5cda9660d9f3d9c5961`;
its 13-case independent audit SHA-256 is
`602a6917d1919b4310806f64080f076985188ce6922415395f1a0d7619a073ba`.

`full-raw1410-refinement-v1` adds all 739 raw incidence classes to the 671-type
union. All 739 source attacks and exact 24-cell incidences were independently
replayed, totaling 182,949 states; the cold library SHA-256 is
`a756e452c08c67cf81a002d0c40ba63da8c159b08102768f4a7b37799250ca99`.
The 1410-type job SHA-256 is
`4f6bad89f80ba0f79b5594ac7991c4758a18c730108a96aa104ea321277cbb08`.
It obtains 9 SAT / 1 UNSAT from ten cases, with summary SHA-256
`5da5e2e95d1c425ae2fae1630a674bd5ebda93052b1cf45cd67ef6b39249f88d`.
Its independent audit replays all 739 attacks again and verifies every case,
including rescanning all final SAT models against the complete 1410-type union.
The audit SHA-256 is
`63f72d50334ed4f8bd05dc797ae2388f8b090d62ae02162f174dd976f63970e7`.

The raw source-audit stage finished before its predecessor's audit file was
published. The later assembly command therefore used the independent assembler
`tools/assemble_paired_full_raw_library_refinement.py`. Do not repeat the already
complete source-mining stage merely to reassemble a job.

The exact24 LocalGame experiment on the nine final SAT witnesses has completed.
It added 37 independently replayed types and closed the 1447-type structural
frontier at 0 SAT / 61 UNSAT. Its recovery entry is
`raw1410-fresh-exact24-v1/sealed-collection-final1447-r1/manifest.json`, SHA-256
`84107e195a17b1c9c0c2b97edfd0fd6e5ac3f61e98b5ef98b64e322761a195f2`.
The full404 promotion entry is `full404-final-acceptance-collection-v1.json`,
SHA-256 `f79d39a2e450ef6ca5dbb9cbe497f4130299eb3ca760525af636d2e17efbec17`.
Raw-source attacks are valid paired 24-cell clauses without waiting for bounded
minimality; additional 36/48-cell transport claims require their own proof.

All work in this companion ran locally. Any new computation remains subject
to the overall 2026-09-06 22:08 UTC cutoff, the resource rules, and the quota
handoff threshold. This completed collection does not authorize a later run.
