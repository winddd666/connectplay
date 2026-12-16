# G7: a separate 232/240 construction and local strategy tests

Run `python3 -B certificates/g7-interfaces-and-locality-v1/verify_all.py`.
The four packages use only the Python 3.10+ standard library, offline.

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
