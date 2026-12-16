# G7: a wider open strip and the cold-window threshold

Run `python3 -B certificates/g7-boundaries-and-cold-windows-v1/verify_all.py`.
All verifiers run offline using Python 3.10+ standard library only. The
rank-three supplement links the previously published lemmas it uses.

- [Width-14 radius-3 strip](radius-bridge14/README.md): from empty,
  guards 152/152 real in-band seven-windows in the stated period.
  Unshifted horizontal replication covers only 162/224 plane windows.
  Every active core response is real and at Chebyshev distance at most
  three; the general contract permits a pass only if no legal nearby
  point exists.
- [Rank-three components and small cores](rank3-small-core/README.md):
  linearly intersecting fixed rank-two/three duties, at most three per
  point, and a hard pair in each component give the sharper upper bound
  3347/3456. Dropping the hard-pair condition does not give this upper
  bound; it reduces the possible high-count unrooted cores to a finite
  size range in this supplement.
- [Four free cells, general k](all-k-free/README.md): for every k≥6,
  the stated fixed-pairing and cold-window hypotheses give a k-move
  safety margin with four free cells; three can fail in a reachable
  position. This is not a forced Black opening.
- [Short bridges](short-bridge/README.md): an exact test for a horizon
  under the given mandatory-pair-response rule. Its negative direction
  is not an impossibility for unrestricted White.

- [Three mirrored signals](triple-seam/README.md): two actual disjoint
  windows form a finite separation inside the stated mirrored monotone
  protocol. Three markers suffice and two do not. This is not an
  impossibility for arbitrary interactive protocols.

- [Linear three-load without anchoring](linear-three-load/README.md):
  135/136 is a strict full-plane upper bound with no anchoring, grid,
  period, or component-size assumption. It still requires fixed linear
  rank-two/three duties and at most three duties per point. White may
  use global history and respond anywhere. This number is weaker than
  the anchored upper bound because the hypotheses are broader.

These are pure-blocking results. No new whole-plane coverage record is claimed.
