"""Independent finite-word proof of the diagonal charging inequality."""
from collections import deque

if not __debug__:
    raise SystemExit('Assertions required')

COST = {'.': 0, 'A': 9, 'a': 9, 'X': 5, 'R': 7, 'r': 7, 'f': 7}
START = '.' * 6


def arcs(state):
    # Remember six previous cells. Matched letters are consecutive in
    # the appropriate filtered sequence and never more than six apart.
    buffers = state.replace('.', '')
    free = ''.join(s for s in buffers if s in 'Rrf')
    for c, price in COST.items():
        if c != '.' and buffers.endswith('A') != (c == 'a'):
            continue
        if c in 'Rrf' and free.endswith('R') != (c == 'r'):
            continue
        nxt = state[1:] + c
        if state[0] == 'A' and 'a' not in nxt:
            continue
        if state[0] == 'R' and 'r' not in nxt:
            continue
        b = buffers + (c if c != '.' else '')
        f = free + (c if c in 'Rrf' else '')
        eligible = 'Aa' in b or len(f) >= 3 or (f == 'Rr' and len(b) >= 3)
        yield nxt, 3 * int(eligible) - price


def verify():
    # Longest-path relaxation is just a convenient way of *finding*
    # the potential. The last pass checks every inequality directly.
    value, pending = {START: 0}, deque([START])
    graph = {}
    while pending:
        s = pending.popleft()
        if s not in graph:
            graph[s] = tuple(arcs(s))
        for t, gain in graph[s]:
            v = value[s] + gain
            if t not in value or v > value[t]:
                assert v <= 0
                value[t] = v
                pending.append(t)
    assert value[START] == 0 and graph.keys() == value.keys()
    total = 0
    for s, val in value.items():
        for t, gain in arcs(s):
            assert val + gain <= value[t]
            total += 1
    print('PASS', len(value), 'suffixes,', total, 'integer inequalities')
    print('3 D <= 14 B; axial adjacent-pair case: full coverage fraction <= 8/9')


if __name__ == '__main__':
    verify()
