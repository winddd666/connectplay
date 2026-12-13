"""Extract and verify a readable rule certificate from a residual DAG.

The stored residual certificates say, for every white-to-move state, which
vertex white plays.  That is 346,853 decisions for one joint block -- correct,
but not something a human can read.

This tool asks whether those decisions are the output of a short rule plus a
small table of exceptions:

  R1  rank every active vertex by the weighted coverage score
        score(v) = sum over edges e containing v of 2^(3*(7 - min(7, |e|)))
      skipping incidence twins (vertices that lie in exactly the same edges as
      an already-kept vertex, first one in ascending label order wins), then
      break ties by the smallest label;
  R2  play the top-ranked vertex.
  E   the exception table overrides R1/R2 on the states it lists.

`extract` writes that rule plus its exception table next to the source
certificate; `verify` replays the game using only the rule and the table -- it
never reads a stored move -- and checks that it reproduces every stored move
and never lets black complete a target.

Usage:
  python tools/residual_rule.py extract <certificate.json.gz> <out.json.gz>
  python tools/residual_rule.py verify  <certificate.json.gz> <out.json.gz>
"""

import gzip
import hashlib
import json
import sys
from collections import Counter

from connectplay.block_residual import _validated_targets

WEIGHT_SHIFT = 3
WEIGHT_BASE = 7


def fam_of_masks(masks):
    return frozenset(frozenset(i for i in range(m.bit_length()) if m >> i & 1)
                     for m in masks)


def masks_of_fam(fam):
    return tuple(sorted(sum(1 << i for i in e) for e in fam))


def minimal(fam):
    return frozenset(edge for edge in fam if not any(other < edge for other in fam))


def normalize(fam):
    """Canonical masks plus the dense-label -> input-label vertex map."""
    keep = minimal(fam)
    if not keep:
        return (), []
    vertices = sorted(set().union(*keep))
    relabel = {vertex: i for i, vertex in enumerate(vertices)}
    canon = tuple(sorted(sum(1 << relabel[v] for v in edge) for edge in keep))
    return canon, vertices


def score_of(bit, fam):
    return sum(1 << (WEIGHT_SHIFT * (WEIGHT_BASE - min(WEIGHT_BASE, len(edge))))
               for edge in fam if bit in edge)


def ranking(canon):
    """The rule's move order: (score, dense label), best first, twins dropped."""
    fam = fam_of_masks(canon)
    active = sorted(set().union(*fam)) if fam else []
    kept = []
    for bit in active:
        if any(all((bit in edge) == (other in edge) for edge in fam) for other in kept):
            continue
        kept.append(bit)
    scored = [(score_of(bit, fam), bit) for bit in kept]
    scored.sort(key=lambda pair: (-pair[0], pair[1]))
    return scored


def rule_move(canon, exceptions, empty_count):
    """The rule's answer for one state: table first, then the ranking."""
    override = exceptions.get((empty_count, canon))
    if override is not None:
        return override
    ranked = ranking(canon)
    return ranked[0][1] if ranked else -1


def replay(proof, decide):
    """Walk the game with `decide` choosing white's replies.

    Black branches over every active vertex plus a neutral pass; white uses
    `decide`.  Returns (white states seen with their move, failures).
    """
    size = proof["size"]
    root = _validated_targets(size, proof["targets"])
    decisions = {}
    failures = []
    stack = [(size, root)]
    seen = {(size, root)}
    while stack:
        empty_count, edges = stack.pop()
        fam = fam_of_masks(edges)
        active = sorted(set().union(*fam)) if fam else []
        for black in active + ([-1] if len(active) < empty_count else []):
            after_black = frozenset(edge - {black} for edge in fam)
            if any(not edge for edge in after_black):
                failures.append(("black completed a target", empty_count, edges, black))
                continue
            if not after_black:
                continue
            white = decide(empty_count - 1, normalize(after_black)[0])
            decisions[(empty_count - 1, normalize(after_black)[0])] = white
            if white == -1:
                continue
            canon, vertices = normalize(after_black)
            after_white = frozenset(edge for edge in after_black if vertices[white] not in edge)
            if not after_white:
                continue          # white discharged the block: solved game ends
            nxt = normalize(after_white)[0]
            if nxt and (empty_count - 2, nxt) not in seen:
                seen.add((empty_count - 2, nxt))
                stack.append((empty_count - 2, nxt))
    return decisions, failures


def load(path):
    with gzip.open(path) as handle:
        return json.load(handle)


def sha256(path):
    with open(path, "rb") as handle:
        return hashlib.sha256(handle.read()).hexdigest()


def write_artifact(path, payload):
    """Write an artifact whose bytes depend only on its content.

    ``gzip.open`` stamps the current time into the header and embeds the output
    basename in a FNAME field, so the same rule produced at two different
    moments, or under two different filenames, hashes differently -- and no
    recorded SHA-256 could ever be reproduced from the rule itself. Pin both to
    constants so the digest is a function of the content and nothing else.
    """
    blob = json.dumps(payload, separators=(",", ":")).encode()
    with open(path, "wb") as raw, gzip.GzipFile(
        filename="", mode="wb", fileobj=raw, compresslevel=9, mtime=0
    ) as handle:
        handle.write(blob)


def extract(cert_path, out_path):
    proof = load(cert_path)["certificate"]["defense"]
    table = {(empty_count, tuple(edges)): move
             for empty_count, edges, move in proof["choices"]}
    decisions, failures = replay(proof, lambda e, c: table.get((e, c), -1))
    if failures:
        print("source certificate is not closed: %d failures" % len(failures))
        return 1

    exceptions = {}
    kinds = Counter()
    for (empty_count, canon), stored in decisions.items():
        ranked = ranking(canon)
        top = ranked[0][1] if ranked else -1
        if stored == top:
            continue
        rank = [bit for _, bit in ranked].index(stored) + 1 if stored in [b for _, b in ranked] else -1
        kinds["pass" if stored == -1 else "rank-%d" % rank] += 1
        exceptions[(empty_count, canon)] = stored

    # The rule must now reproduce every stored decision by construction.
    mismatch = sum(1 for key, stored in decisions.items()
                   if rule_move(key[1], exceptions, key[0]) != stored)
    artifact = {
        "format": "residual-rule-v1",
        "source_certificate": cert_path,
        "source_sha256": sha256(cert_path),
        "size": proof["size"],
        "declared_targets": sorted(proof["targets"]),
        "rule": {
            "R1": "rank active vertices by score(v) = sum_{e containing v} "
                  "2^(3*(7 - min(7,|e|))), dropping incidence twins (first in "
                  "ascending label order kept), ties to the smallest label",
            "R2": "play the top-ranked vertex",
            "E": "the exception table overrides R1 and R2 on the states it lists",
            "weight_shift": WEIGHT_SHIFT,
            "weight_base": WEIGHT_BASE,
        },
        "white_states": len(decisions),
        "exceptions": [[empty_count, list(canon), move]
                       for (empty_count, canon), move in sorted(exceptions.items())],
    }
    write_artifact(out_path, artifact)

    print("source                       %s" % cert_path)
    print("stored white decisions       %d" % len(proof["choices"]))
    print("white states reached         %d" % len(decisions))
    print("rule-exact states            %d (%.4f%%)" % (
        len(decisions) - len(exceptions),
        100.0 * (len(decisions) - len(exceptions)) / max(1, len(decisions))))
    print("exceptions                   %d  %s" % (len(exceptions), dict(sorted(kinds.items()))))
    print("mismatch after table         %d" % mismatch)
    print("artifact                     %s" % out_path)
    return 0 if mismatch == 0 else 1


def verify(cert_path, rule_path):
    proof = load(cert_path)["certificate"]["defense"]
    artifact = load(rule_path)
    table = {(empty_count, tuple(edges)): move
             for empty_count, edges, move in proof["choices"]}
    exceptions = {(empty_count, tuple(canon)): move
                  for empty_count, canon, move in artifact["exceptions"]}

    # Pass 1: does the rule reproduce the stored certificate, reading no moves?
    decisions, failures = replay(
        proof, lambda e, c: rule_move(c, exceptions, e))
    if failures:
        print("FAIL: rule play lets black complete a target: %s" % (failures[0],))
        return 1
    stored_decisions, _ = replay(proof, lambda e, c: table.get((e, c), -1))
    missing = [key for key in stored_decisions if key not in decisions]
    differ = [key for key in stored_decisions
              if key in decisions and decisions[key] != stored_decisions[key]]
    print("stored decisions             %d" % len(stored_decisions))
    print("rule-reached decisions       %d" % len(decisions))
    print("stored decisions missed      %d" % len(missing))
    print("decisions that differ        %d" % len(differ))
    print("black completions under rule %d" % len(failures))

    # Pass 2: closure -- the rule's own play must never leave the stored state
    # set, otherwise reproducing stored moves would prove nothing.
    outside = [key for key in decisions if key not in stored_decisions]
    print("rule states outside stored   %d" % len(outside))
    ok = not missing and not differ and not failures and not outside
    print("VERDICT %s" % ("OK" if ok else "FAILED"))
    return 0 if ok else 1


def main():
    if len(sys.argv) != 4:
        print(__doc__)
        return 2
    command, cert_path, out_path = sys.argv[1:4]
    if command == "extract":
        return extract(cert_path, out_path)
    if command == "verify":
        return verify(cert_path, out_path)
    print(__doc__)
    return 2


if __name__ == "__main__":
    sys.exit(main())
