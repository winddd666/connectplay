# G7: nonlocal certificate limits and a cold-window decoy

Run `python3 -B certificates/g7-nonlocal-boundaries-v1/verify_all.py`.
Seven computational checks use only the Python 3.10+ standard library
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

- [A physical infinite rail](real-rail/README.md): exact finite and
  infinite running strategies on stated real sevens plus fixed short duties.
  An n-station chain has worst-case optimal transfer count floor(n/2)
  for its internal seams. An infinite chain admits no partition into
  finite blocks with every reply remaining in the attacked block, even
  if the blocks share the whole history.
- [Checkerboard-color buffer budget](color-buffer/README.md): under
  declared opposite-color hard pairs, full-plane defense would leave at
  least three sevenths of points outside those pairs. If axis windows
  are almost all directly guarded by adjacent hard dominoes, total
  coverage is at most eight ninths under the stated premises.

- [Width-15 relay](radius-bridge15-relay/README.md): one bilateral
  handoff protects the horizontal window not guarded by the fixed short
  duties. As a result White covers 168/168 in-strip windows with true
  radius-3 replies. Direct plane replication gives only 198/240. This
  positive uses cross-core play excluded by the width-15 wall above.

These statements concern pure blocking; none is a new full-plane
coverage record or a solution of G7.
