"""Set-based replay of certificates for a restricted Maker preparation budget.

Each reachable Maker node gives a legal Defender reply to every move that
remains within the budget. This proves refutation only in the restricted game.
"""

FORMAT = "connectplay-quiet-budget-refutation128-v1"


def replay_refutation(proof, size, targets, budget):
    if type(size) is not int or size < 2 or size > 128 or size % 2:
        raise ValueError("size must be even and between 2 and 128")
    if type(budget) is not int or budget < 0 or budget > size // 2:
        raise ValueError("invalid quiet budget")
    targets = tuple(targets)
    if any(type(mask) is not int or mask <= 0 or mask >> size for mask in targets):
        raise ValueError("invalid physical target")
    if (not isinstance(proof, dict) or proof.get("schema") != FORMAT
            or proof.get("status") != "refuted" or proof.get("board_size") != size
            or proof.get("raw_targets") != list(targets)
            or proof.get("quiet_budget") != budget):
        raise ValueError("proof root identity or status differs")

    def cells(mask):
        if type(mask) is not int or mask < 0 or mask >> size:
            raise ValueError("invalid occupation mask")
        return frozenset(i for i in range(size) if mask & (1 << i))

    def state_key(value):
        if not isinstance(value, list) or len(value) != 3:
            raise ValueError("malformed state")
        black, white, quiet = value
        cells(black)
        cells(white)
        if type(quiet) is not int or not 0 <= quiet <= budget:
            raise ValueError("invalid remaining budget")
        return tuple(value)

    entries = proof.get("nodes")
    if not isinstance(entries, list):
        raise ValueError("missing certificate nodes")
    rows = {}
    for row in entries:
        if not isinstance(row, dict) or set(row) != {"state", "replies"}:
            raise ValueError("malformed node")
        key = state_key(row["state"])
        if key in rows or not isinstance(row["replies"], list):
            raise ValueError("duplicate node or malformed replies")
        rows[key] = row["replies"]

    target_sets = [cells(mask) for mask in targets]
    pending, seen = [(0, 0, budget)], set()
    transitions, quiet_transitions, dead_leaves, max_depth = 0, 0, 0, 0
    while pending:
        key = pending.pop()
        if key in seen:
            continue
        seen.add(key)
        if key not in rows:
            raise ValueError("missing reachable successor")
        black, white, quiet = cells(key[0]), cells(key[1]), key[2]
        if black & white or len(black) != len(white):
            raise ValueError("illegal occupancy or turn")
        max_depth = max(max_depth, len(black))
        live = [target - black for target in target_sets if not target & white]
        if any(len(rest) <= 1 for rest in live):
            raise ValueError("refutation reaches an immediate Maker win")
        if not live:
            if rows[key]:
                raise ValueError("moves after every target is blocked")
            dead_leaves += 1
            continue

        free = set(range(size)) - black - white
        pairs = [rest for rest in live if len(rest) == 2]
        supplied = {}
        for edge in rows[key]:
            if (not isinstance(edge, list) or len(edge) != 3
                    or type(edge[0]) is not int or type(edge[1]) is not int):
                raise ValueError("malformed reply")
            if edge[0] in supplied:
                raise ValueError("duplicated Maker move")
            state_key(edge[2])
            supplied[edge[0]] = edge
        required = set()
        for move in sorted(free):
            threats = {next(iter(pair - {move})) for pair in pairs if move in pair}
            if len(threats) >= 2:
                raise ValueError("Maker has a double threat")
            is_quiet = not threats
            if is_quiet and quiet == 0:
                continue
            required.add(move)
            edge = supplied.get(move)
            if edge is None:
                raise ValueError("budget-permitted Maker move lacks a reply")
            reply = edge[1]
            if reply not in free - {move}:
                raise ValueError("illegal Defender reply")
            if threats and reply not in threats:
                raise ValueError("forced reply failed to block singleton")
            expected = (sum(1 << cell for cell in black | {move}),
                        sum(1 << cell for cell in white | {reply}),
                        quiet - int(is_quiet))
            if tuple(edge[2]) != expected:
                raise ValueError("successor or quiet budget differs")
            transitions += 1
            quiet_transitions += int(is_quiet)
            pending.append(expected)
        if set(supplied) != required:
            raise ValueError("certificate contains extra Maker moves")
    if seen != set(rows):
        raise ValueError("unreachable certificate nodes")
    return {"verified": True, "certificate_states": len(seen),
            "transitions": transitions, "quiet_transitions": quiet_transitions,
            "all_targets_blocked_leaves": dead_leaves,
            "max_maker_moves_in_certificate": max_depth,
            "quiet_budget": budget,
            "boundary": "Refutes only Maker strategies whose every branch uses at "
            "most the specified number of nonwinning moves creating no singleton. "
            "It is not an unrestricted LocalGame defense certificate."}
