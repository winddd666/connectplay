# ConnectPlay G7: local strip defense and limits on fixed obligations

Run `python3 -B certificates/g7-strips-and-obligations-v1/verify_all.py`.
The bundled certificates are offline, use only Python 3.10+ standard
library, and require no externally stored data.

- [Radius-3 open strip defense](radius-open/README.md): from empty, the
  W11 and W12 open vertical strips guard all 104/104 and 120/120
  within-strip true seven-windows in the respective periods. A finite
  19×16 board guards all 658. Every reply uses a real cell within distance
  three in the Chebyshev metric. Whole-plane coverage by plain horizontal
  copies is only 144/176 and 171/192, respectively.
- [Budget of hard diagonal pairs](diagonal-pair-budget/README.md):
  a bound on how many real falling diagonals can be *directly witnessed by
  fixed hard pairs*, retaining specified axis duties and rising windows.
  This is not an upper bound on total coverage or dynamic handoff.
- [Anchored three-load bound](anchored-three-load/README.md): an unbounded
  component-size upper bound of 55/56 for specified linear pair/triple
  duties, at most three per point, each component containing a hard pair.
  Not a bound on arbitrary pure-blocking strategies.
- [Four-corner choice in five-site crosses](four-corners/README.md): even
  arbitrary nonperiodic choices among four hard diagonal pairs per cross
  are capped at 271/280 when the two axis duties also remain. This bounds
  that responsibility architecture, not all White strategies.
- [Activated windows are not enough](activated-seven/README.md):
  a legal reachable position where one pairing guards every already
  activated live window, yet Black can fill a previously cold seven
  in exactly seven more moves. The prefix is cooperative, not a
  forced Black win from empty.

These statements refer to physically distinct cells and true seven-windows.
They do not improve the existing whole-plane coverage record.
