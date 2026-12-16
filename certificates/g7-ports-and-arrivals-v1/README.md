# Parity at seams and on diagonals; bounded rematching

Three separate pure-blocking results, not a single combined strategy.

- [Finite port parity](port-parity/README.md): pair the odd residual stations with dummy edges to bound real crossings, total distance, and all tree cuts, including forced filler replies. Requires a safe local game at each station and complementary target compatibility.
- [Whole diagonal lines](radius-parity/README.md): with radius-three replies one can guard all horizontal, vertical and one diagonal direction plus any three same-parity lines of the fourth direction in each parity. This gives a restriction on the union of winning leaves of any radius-three Black attack tree. The radius-four variants give sparse infinite line sets and stronger clustered obstructions. These are not full coverage.
- [Vertical arrivals](spacing-nine/vertical.md): spaced y-coordinates allow indefinitely maintaining radius-three five-free reserves by changing at most two old packets (seven old pairs) per insertion. The same class already defeats every append-only policy within four Black moves. No old White stones move. The bundled base checker is reused to generate the packets.

```sh
python3 -B certificates/g7-ports-and-arrivals-v1/verify_all.py
```
