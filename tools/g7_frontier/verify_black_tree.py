#!/usr/bin/env python3
"""Independent zero-trust verifier for Black-wins Maker-Breaker proof trees exported by vct_t32."""

import json
import sys


def verify_tree(data):
    N = data["N"]
    init_b = int(data["init_b"], 16)
    init_w = int(data["init_w"], 16)
    duties = [int(h, 16) for h in data["duties_hex"]]
    full_mask = (1 << N) - 1

    if init_b & init_w:
        return False, "init_b and init_w overlap"

    checked_nodes = 0

    def has_win(b):
        return any((d & b) == d for d in duties)

    def has_double_threat(b, w):
        occ = b | w
        threats = 0
        for d in duties:
            if d & w:
                continue
            rem = d & ~occ
            if rem == 0:
                return True
            if (rem & (rem - 1)) == 0:
                threats |= rem
                if threats & (threats - 1):
                    return True
        return False

    def check(node, b, w):
        nonlocal checked_nodes
        checked_nodes += 1
        mv = node["move"]
        if not (0 <= mv < N):
            return False, f"illegal move {mv}"
        bit = 1 << mv
        if (b | w) & bit:
            return False, f"move {mv} on occupied cell"
        nb = b | bit
        if node.get("win", False):
            if not (has_win(nb) or has_double_threat(nb, w)):
                return False, f"claimed win at move {mv} without completed duty or double threat"
            return True, "ok"
        if has_win(nb):
            return True, "ok"

        occ = nb | w
        avail = full_mask ^ occ
        if avail == 0:
            return False, "board full without Black win"

        if "forced" in node:
            f = node["forced"]
            fbit = 1 << f
            if not (avail & fbit):
                return False, f"forced reply {f} not available"
            # Verify that if White plays anything OTHER than f, Black wins immediately on f
            # (i.e. nb | fbit completes a duty)
            if not has_win(nb | fbit):
                return False, f"forced reply {f} is NOT a real immediate winning threat"
            return check(node["child"], nb, w | fbit)
        else:
            replies = {int(k): v for k, v in node["replies"].items()}
            default_child = node["default"]
            # Check EVERY legal White reply
            m = avail
            while m:
                lsb = m & -m
                wm = lsb.bit_length() - 1
                m ^= lsb
                child = replies.get(wm, default_child)
                ok, msg = check(child, nb, w | lsb)
                if not ok:
                    return False, f"after b={mv}, w={wm}: {msg}"
            return True, "ok"

    ok, msg = check(data["tree"], init_b, init_w)
    return ok, f"{msg} (verified_nodes={checked_nodes})"


if __name__ == "__main__":
    path = sys.argv[1]
    with open(path) as f:
        data = json.load(f)
    ok, msg = verify_tree(data)
    print(f"{'PASS' if ok else 'FAIL'}: {path} -> {msg}")
    sys.exit(0 if ok else 1)
