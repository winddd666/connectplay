# Full-library scope correction

The paired, triple, and four-domain incremental runner separates fresh models
against `job["types"]` only. Its common SAT auditor also scans only that list.
The job's `prior_types` are not re-separated after the model changes.

- Paired/triple incremental SAT means: the final assignment satisfies the
  finite prior clauses carried by its baseline plus every new-library type.
- Four incremental SAT means: the final assignment satisfies its finite
  coverage/pair/core relaxation plus every new-library type.
- Neither SAT status establishes closure under `prior_types + types`.
- Incremental UNSAT remains valid after adding omitted sound prior-type clauses.
- r9/r10 may continue for their UNSAT yield. Their SAT outputs remain a weak
  frontier until a fresh-model full-union refinement and audit are performed.

The detailed derivation and corrected replay protocol are recorded in
`docs/DEFENSE_INCREMENTAL_FULL_LIBRARY_SCOPE_20260907.md`. Existing outputs are
preserved as records of the weaker computation.
