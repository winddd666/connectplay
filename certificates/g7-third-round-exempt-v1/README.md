# The third round on width 11 and exempt cross centers

These are separate notions of locality.

- [The third-round gate](third-gate/README.md): for a specified second Black move chosen after White's first reply, two individual sites on the far boundary of a width-11 board decide whether the five-free reserve can survive the third round at endpoint radius three. The obstruction uses only legal Black moves; the positive side is only for the stated challenge. Not a seven-win or a bound on the reach of an actual White stone.
- [Exempt centers](radius-exempt/README.md): for each specified Lee-cross partition, a true-window defense with radius-three physical replies must allow at least one ninth of centers to escape both fixed local arm contracts. With unlimited reply reach the proved lower bound is 38/455. The radius-three fraction is attained with preplaced White at exempt stations, not as an empty-board construction.

```sh
python3 -B certificates/g7-third-round-exempt-v1/verify_all.py
```
