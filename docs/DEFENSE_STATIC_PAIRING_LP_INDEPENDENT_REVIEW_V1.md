The independent review accepts the two exact 176/192 bounds in
`certificates/defense-static-pairing-lp-v1/extended-with95-v1/`. Their scope is
the declared abilities of 295 source policies, the additional 6,688 literal
target families, and every static disjoint matching **inside each actual
24-cell block** of the specified g0 or g1 tiling. A block may choose its option
independently of every other block. This includes every strategy period; it
does not include pairings that cross the physical blocks, other shapes, or
arbitrary undeclared dynamic defenses.

The local inequality needs no optimizer result. For a fractional matching
`x`, each covered-line indicator satisfies `0 <= y_l <= 1` and
`y_l <= sum_{e inside I_l} x_e`. Nonnegative witnesses with
`a_l + b_l >= q_l` and `u_i + u_j >= sum_{l containing {i,j}} b_l` give

```
sum_l q_l y_l
  <= sum_l a_l + sum_e x_e sum_{l containing e} b_l
  <= sum_l a_l + sum_i u_i sum_{e incident to i} x_e
  <= sum_l a_l + sum_i u_i
  <= t_k.
```

All integral complete and partial matchings are feasible fractional matchings.
The checker separately requires `t_k` to exceed every declared policy's actual
weighted capacity. At the global level,
`covered <= 1-q + q*(number of blocks certifying the line)` gives
`U = N - sum(q) + sum(t_k)`. Different real lines that fold to the same periodic
class must remain separate terms in a block's local capacity. Arbitrary
nonperiodic assignments satisfy the corresponding upper density on growing
rectangular windows: bounded block diameter leaves a boundary contribution
proportional to perimeter. This is not an unqualified bound for every finite
window.

The implementation checks every displayed inequality using `Fraction`.
Numerical recovery clips only the proposed weights, reconstructs
`a_l=max(0,q_l-b_l)`, computes the largest pair deficit exactly and increases
every `u_i` by half that deficit when positive. Every pair then receives at
least its missing amount. Finally it recomputes `t_k` from the larger of the
matching witness and the maximum over all declared signatures. The supplied
floating `a`, `t`, objective and solver status have no proof authority. A poor
proposal can yield a weak bound or unknown; it cannot bypass these checks.

The independent audit rebuilt all four blocks' 792 actual lines by literal
coordinate bounding boxes, retained 120 repeated periodic residues, and
recomputed all 27,932 policy signatures. It reconstructed every target family
in order from the byte-bound original files and checked the small ordinary or
transport-aware source bindings. The 95 policy is appended after the 6,688
literal families; the count 295 must not be interpreted as a contiguous safe
prefix. Separate source-geometry checks confirm the complete tilings equal the
original audited files. Large game proofs were not replayed again. Those
proofs establish the prior safe labels; the upper-bound argument remains valid
even when extra literal ability rows have no asserted safety.

The independently recomputed kind bounds are:

| Geometry | Kind 0 | Kind 1 | Global bound |
| --- | --- | --- | --- |
| g0 | 400152/24397 | 399365/24397 | 176 |
| g1 | 230733/14101 | 254043/14101 | 176 |

Each kind checks 198 line constraints and all 276 unordered pairs. In these
four witnesses the declared-policy maximum, matching bound and `t_k` coincide.
Nine additional 4-, 6- and 8-cell controls independently encoded the entire
continuous primal in exact QF_LRA and asked for a score greater than the repaired
local bound. All were UNSAT, including repeated residues, positive `a` values
and deliberately false negative floating `t` proposals.

The audit is
`certificates/defense-static-pairing-lp-independent-v1/completed-v1/audit.json`,
SHA `314f305b60e72862aca8b2a6d297ceaa3168ff9787665ce100d41e61099dfd23`.
It includes source snapshots and each original problem/result hash. Reviewed
checker SHA is
`793579198f5abfea597f01ee2c9f29c0c455a838eb7d7dd0e0574daa55f8828b`;
reviewed numerical proposer SHA is
`d52cca1fe49ca7e3df637b3938abf9a596dcb6360d561aeeca8a3db9882908f0`.
Later 96 or u2-90 policies require a separately bound extension.

For subsequent dynamic pricing, a threshold strictly above the already checked
`t_k` excludes every static pairing before any game search. With exact scale
`L` and integral `L*t_k`, use `L*t_k+1`. The old full dual must remain attached
and independently valid; its local maximum must not be replaced by a smaller
finite-library score when the matching witness is larger. A new safe column
exceeding this threshold still needs a new global bound or construction before
any global improvement is claimed.
