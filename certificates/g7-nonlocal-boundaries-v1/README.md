# G7: nonlocal certificate limits and a cold-window decoy

Run `python3 -B certificates/g7-nonlocal-boundaries-v1/verify_all.py`.
Four computational checks use only the Python 3.10+ standard library
and included data. The additional horizon result is a separately
reviewed hand proof, not counted as an executable check.

- [Mirror gates are incomplete](gate-limit/README.md): two actual
  seven-windows with additional local obligations distinguish true
  global play from every finite number of complementary monotone
  mirror markers under the two-sided protocol. It rules out neither
  general stateful coordination nor all finite communication.
- [Five-site rigidity](five-rigidity/README.md): the cap 271/280
  applies without a grid or period for partitions into at most five
  sites with the stated saturated, directly defended axis directions
  and a prescribed class of hard cross-arm obligations.
- [Width-15 two-core wall](radius-bridge15-wall/README.md): four row
  phases fail for vertically periodic independent 5×4 cores and
  neighboring corridors; it does not rule out changing partition or
  letting White coordinate between the cores.
- [A cold-window decoy](four-free-decoy/README.md): from a constructed,
  reachable position the Black attack with one outside decoy succeeds
  in exactly eight moves despite four free cells per unmatched cold
  window. Not a forced attack from the empty position.
- [Five free cells through nine moves](five-free-nine/README.md):
  read the separate sufficient-condition proof and its hypotheses.

These statements concern pure blocking; none is a new full-plane
coverage record or a solution of G7.
