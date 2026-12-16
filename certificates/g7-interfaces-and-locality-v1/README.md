# G7: a separate 232/240 construction and local strategy tests

Run `python3 -B certificates/g7-interfaces-and-locality-v1/verify_all.py`.
The six packages use only the Python 3.10+ standard library, offline.

- [Five-site cross relay](cross-pulse/README.md): a distinct physical
  partition achieves 232/240. Relative to its own all-A comparison it
  adds six SE windows and loses two NE windows. It ties the earlier
  coverage ratio, not literal set inclusion and not a new record.
- [Two mirrored signals](dual-seam/README.md): a finite physical two-window
  interface works with two monotone mirror markers but with none of the
  zero- or one-marker choices in this model. It is not a lower bound for
  unrestricted interactive protocols.
- [Potential-rule counterexample](delayed-risk/README.md): an empty 20×20
  example defeats a specified family of one- and two-ply ES score rules,
  including adaptive parameters in the stated ranges, not arbitrary play.
- [Radius three through move fifteen](radius-fifteen/README.md): starting
  empty, White can prevent Black from filling a seven through Black's
  fifteenth move with replies at radius at most three in the specified
  metric. It does not assert that Black wins on move sixteen.

## Matching upper bound and a separate radius obstruction

- [Five-site cross wall](cross-wall/README.md): if every cross retains the
  stated two axial triples and one specified diagonal pair, the exact
  real-window density ceiling is 29/30 even for nonperiodic assignments
  and unrestricted White moves. This does not bar other duties.
- [Thirteen target lines](radius-thirteen-lines/README.md): a radius-3
  static defender rules out an attack tree with only thirteen lines
  in the union of all leaf witnesses. The union condition is not a
  per-history requirement and is separate from the move-fifteen bound.
