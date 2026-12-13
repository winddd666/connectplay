import random
import subprocess
import sys

sys.path.insert(0, "/home/xzq/projects/connectplay/src")
import connectplay.response_transfer as rt


def verify_dag(edges, dag_lines):
    """Independent bottom-up (B, F) verifier for Maker-Breaker attack DAG."""
    nodes = []
    for line in dag_lines:
        parts = list(map(int, line.split()[1:]))
        x = parts[0]
        xbit = 1 << x
        children = parts[1:]
        if len(children) == 1 and children[0] < 0:
            eid = -children[0] - 1
            e = edges[eid]
            assert e & xbit, f"leaf move {x} not in edge {eid}"
            B = e & ~xbit
            F = xbit
            nodes.append((B, F))
        else:
            assert len(children) >= 1
            common_F = None
            union_B = 0
            union_F = 0
            for cid in children:
                cB, cF = nodes[cid]
                assert not (cF & xbit), f"move {x} reused in F of child {cid}"
                common_F = cF if common_F is None else (common_F & cF)
                union_B |= cB
                union_F |= cF
            assert common_F == 0, f"common F not empty: {common_F}"
            B = union_B & ~xbit
            F = union_F | xbit
            assert (B & F) == 0, f"B and F overlap"
            nodes.append((B, F))
    root_B, root_F = nodes[-1]
    assert root_B == 0, f"root B not empty: {root_B}"
    return True


def run_test():
    rng = random.Random(42)
    cases = []
    # Edge cases
    cases.append(("edge_dup_soft1", 4, [0b0111], [0b0001, 0b0001]))
    cases.append(("edge_soft1_hard2", 4, [0b0011], [0b0001]))
    cases.append(("edge_soft1_hard3", 4, [0b0111], [0b0001]))
    cases.append(("edge_soft1_disjoint", 4, [0b1100], [0b0001]))
    cases.append(("edge_two_soft2_same", 4, [], [0b0011, 0b0011]))
    cases.append(("edge_three_soft2_same", 4, [], [0b0011, 0b0011, 0b0011]))
    cases.append(("edge_three_soft2_star", 4, [], [0b0011, 0b0101, 0b1001]))
    cases.append(("edge_soft_empty", 4, [0b0011], [0]))
    cases.append(("edge_hard_size1", 4, [0b0001], [0b0110]))
    cases.append(("edge_empty_both", 4, [], []))
    cases.append(("edge_cycle_4cell", 4, [0b0011, 0b1100], [0b0101, 0b1010, 0b0110]))

    for idx in range(2000):
        n = rng.randint(4, 9)
        nh = rng.randint(0, 6)
        ns = rng.randint(0, 6)
        H = []
        for _ in range(nh):
            k = rng.randint(2, min(4, n))
            vs = rng.sample(range(n), k)
            m = sum(1 << v for v in vs)
            H.append(m)
        S = []
        for _ in range(ns):
            k = rng.randint(1, min(4, n))
            vs = rng.sample(range(n), k)
            m = sum(1 << v for v in vs)
            S.append(m)
        cases.append((f"rand_{idx}", n, H, S))

    inp_lines = []
    case_edges = []
    for label, n, H, S in cases:
        edges = []
        for h in H:
            edges.append(h)
        for i, s in enumerate(S):
            p = n + i
            edges.append(s | (1 << p))
        case_edges.append(edges)
        inp_lines.append(f"{label} 0 0 1 {len(edges)}")
        for e in edges:
            vs = [v for v in range(e.bit_length()) if (e >> v) & 1]
            inp_lines.append(f"{len(vs)} " + " ".join(map(str, vs)))

    proc = subprocess.run(
        ["/tmp/w12_transfer/slanted_zone"],
        input="\n".join(inp_lines) + "\n",
        text=True,
        capture_output=True,
        check=True,
    )

    lines = proc.stdout.strip().splitlines()
    pos = 0
    white_cnt = 0
    black_cnt = 0
    dag_verified = 0
    for (label, n, H, S), edges in zip(cases, case_edges):
        header = lines[pos].split()
        pos += 1
        assert header[0] == label, f"Mismatch label {header[0]} vs {label}"
        verdict = header[1]
        dags = []
        while pos < len(lines) and lines[pos].startswith("DAG "):
            dags.append(lines[pos])
            pos += 1

        py_safe = rt.safe(tuple(H), tuple(S))
        cpp_safe = verdict == "WHITE"
        if py_safe != cpp_safe:
            print(f"MISMATCH on {label}: n={n} H={H} S={S} py={py_safe} cpp={verdict}")
            sys.exit(1)
        if cpp_safe:
            white_cnt += 1
        else:
            black_cnt += 1
            if dags:
                verify_dag(edges, dags)
                dag_verified += 1

    print(f"ALL {len(cases)} CASES MATCHED 100%! WHITE={white_cnt}, BLACK={black_cnt}, DAGs verified={dag_verified}")


if __name__ == "__main__":
    run_test()
