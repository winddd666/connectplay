# Nested seam tickets and the exact price of seeded crosses

Three independently checked results, with separate hypotheses.

- [Two nested crossings](nested-two/README.md): any valid dedicated finite collection of complementary monotone tickets reduces to at most two tickets, and two are necessary in one physical example. That example still needs only one useful real handoff.
- [Three nested crossings](nested-three/README.md): three consecutive physical seven-windows plus the stated local duties admit a three-ticket certificate and do not admit one using two. This is an example, not a general bound for all three-crossing seams.
- [Exact seeded price](radius-seed-price/README.md): with fixed A/B/Z tenets on the Lee-cross stations, the optimal preplaced White densities are 1/30 for radius three and 1/35 for radius four or greater. The latter lower bound holds even without a move-distance limit. Arbitrary two-dimensional seed locations are allowed, and doubly periodic equality has only the stated phases up to translation. These are not empty-board results or lower bounds for arbitrary blocking strategies.

```sh
python3 -B certificates/g7-nested-and-seeded-v1/verify_all.py
```
