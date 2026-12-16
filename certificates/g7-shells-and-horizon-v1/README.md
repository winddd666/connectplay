# G7: eight-site shell packing and the twelve-move safety horizon

Run `python3 -B certificates/g7-shells-and-horizon-v1/verify_all.py`.
Both programs use only Python 3.10+ standard library and included data.
The hand arguments and program scopes are described separately.

- [Real-window charge bound for eight-site shells](eight-shells/README.md):
  retaining the six specified short duties per A8 shell caps coverage at
  759/784 even in arbitrary A8 tilings with cross-shell play. The result
  does not assign real windows to shells beforehand. It is not a bound
  on unrestricted strategies or arbitrary eight-site blocks.
- [Twelve-move safety with six free sites](six-free-twelve/README.md):
  after the current live windows have a common static pairing, sufficient
  free capacity in every unpaired cold window gives a finite safety
  horizon. For k=7 White can prevent Black filling any true seven through
  the next twelve Black turns under these hypotheses. This is not an
  empty-board perpetual strategy.

Both are pure-blocking results, not whole-plane coverage improvements.
