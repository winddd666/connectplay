# G7: linear responsibility ceiling and actual opening checks

Run `python3 -B certificates/g7-linear-and-release-v1/verify_all.py`.
Python 3.10+ standard library, no downloads or external solver. The
linear proof window takes about a minute or two; the checker replays
finite classifications and the README gives the structural argument.

- [Linear three-load below 31/32](linear-below-31/README.md): fixed
  two-/three-point duties, at most one point shared per distinct pair
  of duties, at most three duties per point. With no bound on size,
  no anchoring, no period, and arbitrary White play, full-plane upper
  density is at most 68075/70272, strictly below 31/32. Does not rule
  out dynamic reassignment of duties or longer/nonlinear obligations.
- [Physical charge cascades through the eight gaps](diagonal-cascade/README.md):
  keeping a specified subset of 28 short duties and 16 previously guarded
  physical window classes rules out adding a single copy of any of the
  eight missing window types. White may cross blocks or share history.
  Retaining only the original 232 real windows is a different question.
- [Cold reserve after the first move on open W10/W12](opening-reserve/README.md):
  tracks the maximum free-cell reserve under the stated opening matching
  and its distance constraint. That distance is on matching endpoints,
  not a restriction on the legal White response radius.

- [Two actual opening replies](two-open-moves/README.md): from an
  empty plane, for any first and second Black moves, true neighboring
  White replies and a recomputed matching still protect all activated
  windows while maintaining five free points in each remaining
  unpaired cold window. The result stops after two Black moves.

- [Physical radius-three defense](short-pulse/README.md): preserves
  exactly the previous five-site-cross 232/240 physical guarantees
  using only the actual colors within Chebyshev radius three of the
  latest Black move. No hidden port state or station history is needed.
  The radius-two lower result is under the prescribed short-duty set.

- [Seeded diagonal relay](diagonal-relay/README.md) and [two-axis fan](diagonal-fan/README.md):
  when explicitly stated physical triggers occur, replace short duties
  and protect additional actual real windows while preserving every
  old 232 target. These are not unconditional empty-board density gains;
  the extra copies depend on which stations Black first enters.

No new density record or unrestricted game outcome is claimed.
