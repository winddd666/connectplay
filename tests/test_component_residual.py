"""Component composition, independent game truth, full DAGs and malformed witnesses."""

import copy
import json
import os
import subprocess
from itertools import combinations
from pathlib import Path
from random import Random

import pytest

from connectplay.block_search import LocalGame
from connectplay.component_residual import (
    FORMAT,
    component_subgames,
    connected_components,
    replay_component_residual,
)
from connectplay.pairing_residual import find_pairing, verify_pairing
from connectplay.wide_residual import _family, _normalize, _validated_targets, potential_safe

HARD = [14, 19, 35, 42, 51, 52]  # Safe six-cell family with no static covering matching.
ODD = [7, 28, 112]  # Seven active cells; an eight-cell local game is potential-safe.


@pytest.fixture(scope="module")
def binaries(tmp_path_factory):
    root = Path(__file__).resolve().parents[1]
    directory = tmp_path_factory.mktemp("component-native", numbered=False)
    sanitized = directory / "component-ubsan"
    subprocess.run(["g++", "-O2", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                    str(root / "tools/local_game_component_dfpn.cpp"), "-o", str(sanitized)],
                   capture_output=True, check=True, timeout=60)
    source = directory / "component-header-control.cpp"
    source.write_text(r'''
#include <iostream>
#include "residual_components.hpp"
int main() {
  unsigned size, count;
  std::uint64_t budget;
  while (std::cin >> size >> budget >> count) {
    if (size < 2 || size > 8 || size % 2 || count > 10000) return 2;
    residual_components::Subgame state{size, {}};
    for (unsigned i = 0; i < count; ++i) {
      std::uint64_t mask;
      if (!(std::cin >> mask) || !mask || mask >= (1U << size)) return 2;
      state.edges.push_back(mask);
    }
    residual_components::SmallGame game(state, budget);
    const auto value = game.solve();
    residual_components::Detector detector(budget);
    residual_components::Stats stats;
    std::vector<std::uint64_t> parts;
    const bool leaf = detector.find(size, state.edges, parts, stats);
    const char* status = value == residual_components::Verdict::safe ? "safe" :
        value == residual_components::Verdict::unsafe ? "unsafe" : "unknown";
    std::cout << "{\"status\":\"" << status << "\",\"visited\":" << game.visited
              << ",\"component_safe\":" << (leaf ? "true" : "false") << "}\n";
  }
}
''')
    harness = directory / "header-ubsan"
    subprocess.run(["g++", "-O2", "-std=c++20", "-Wall", "-Wextra", "-Werror",
                    "-fsanitize=undefined", "-fno-sanitize-recover=undefined",
                    "-I", str(root / "tools"), str(source), "-o", str(harness)],
                   capture_output=True, check=True, timeout=60)
    static = root / "certificates/defense-component-residual-v1/component-dfpn-static-v2"
    assert static.is_file()
    return static, sanitized, harness


def batch(binary, cases, *, components=8192, pairing=32, budget=1_000_000, flag=2):
    commands = [" ".join(map(str, [size, budget, flag, len(targets), *targets]))
                for size, targets in cases]
    env = {**os.environ, "CONNECTPLAY_COMPONENT_STATES": str(components),
           "CONNECTPLAY_PAIRING_NODES": str(pairing)}
    result = subprocess.run([str(binary)], input="\n".join(commands) + "\n", text=True,
                            capture_output=True, check=True, timeout=90, env=env)
    assert not result.stderr
    rows = [json.loads(line) for line in result.stdout.splitlines()]
    assert len(rows) == len(cases)
    return rows


def proof(size, targets, answer):
    assert answer["certificate_format"] == FORMAT
    return {"format": FORMAT, "size": size, "targets": targets,
            "defender": answer["status"] == "safe", "choices": answer["residual_choices"],
            "pairing_leaves": answer["residual_pairing_leaves"],
            "component_leaves": answer["residual_component_leaves"]}


def check(size, targets, answer, truth):
    assert answer["algorithm"] == "dfpn-components64-v1"
    assert answer["status"] == ("safe" if truth else "unsafe"), (size, targets, answer)
    certificate = proof(size, targets, answer)
    assert replay_component_residual(size, targets, certificate, truth) == answer[
        "certificate_states"]
    return certificate


def shifted(edges, offset):
    return [edge << offset for edge in edges]


def test_all_four_cell_families_static_ubsan_and_independent_small_solver(binaries):
    cases = [(4, [edge for edge in range(1, 16) if subset >> (edge - 1) & 1])
             for subset in range(1 << 15)]
    truth = [LocalGame(size, targets).safe() for size, targets in cases]
    for binary in binaries[:2]:
        for components in (0, 8192):
            for (size, targets), answer, safe in zip(
                    cases, batch(binary, cases, components=components), truth, strict=True):
                check(size, targets, answer, safe)
    commands = [" ".join(map(str, [size, 8192, len(targets), *targets]))
                for size, targets in cases]
    result = subprocess.run([str(binaries[2])], input="\n".join(commands) + "\n", text=True,
                            capture_output=True, check=True, timeout=30)
    assert not result.stderr
    answers = [json.loads(line) for line in result.stdout.splitlines()]
    assert len(answers) == len(cases)
    for answer, safe in zip(answers, truth, strict=True):
        assert answer["status"] == ("safe" if safe else "unsafe")
        assert not answer["component_safe"] or safe


def test_random_six_eight_and_disconnected_games_against_labelled_truth(binaries):
    rng = Random(202609062039)
    cases = []
    for size in (6, 8):
        pool = [sum(1 << i for i in group) for length in (2, 3, 4)
                for group in combinations(range(size), length)]
        for _ in range(128):
            targets = rng.sample(pool, rng.randrange(1, 19))
            if rng.randrange(3) == 0:
                targets.extend([targets[0], (1 << size) - 1])
            cases.append((size, targets))
    cases += [(8, [*HARD, 192]), (8, [3, 5, 6, 24, 40, 48]),
              (8, [7, 56]), (6, [3, 12, 48])]
    truth = [LocalGame(size, targets).safe() for size, targets in cases]
    for components in (0, 1, 128, 8192):
        for (size, targets), answer, safe in zip(
                cases, batch(binaries[1], cases, components=components, pairing=0),
                truth, strict=True):
            check(size, targets, answer, safe)


def test_zero_component_budget_exactly_preserves_frozen_pairing_dfpn(binaries):
    root = Path(__file__).resolve().parents[1]
    old = root / "certificates/defense-pairing-dfpn-v1/pairing-dfpn-static"
    rng = Random(202609062040)
    cases = [(size, rng.sample(range(1, 1 << size), rng.randrange(1, 20)))
             for size in (6, 8) for _ in range(64)]
    cases += [(8, [*HARD, 192]), (12, HARD + shifted(HARD, 6))]
    for before, after in zip(batch(old, cases),
                             batch(binaries[0], cases, components=0), strict=True):
        for key, value in before.items():
            if key not in {"algorithm", "certificate_format"}:
                assert after[key] == value, (key, before, after)
        assert all(value == 0 for key, value in after.items() if key.startswith("component_"))
        assert not after.get("residual_component_leaves")


def test_connected_partition_checks_actual_support_crossing_and_real_neutral_demand():
    assert connected_components(iter([3, 6, 24])) == (7, 24)
    assert connected_components([3, 12, 6]) == (15,)
    assert connected_components([]) == ()
    for invalid in ([0], [True], [-1], [1 << 64]):
        with pytest.raises(ValueError):
            connected_components(invalid)
    targets = ODD + shifted(ODD, 7)
    parts = [127, 127 << 7]
    children = component_subgames(16, targets, parts)
    assert children == ((8, tuple(ODD)), (8, tuple(ODD)))
    assert sum(count for count, _ in children) == 16
    assert component_subgames(17, targets, parts) == children  # One spare real neutral.
    for count in (14, 15):
        with pytest.raises(ValueError, match="insufficient real neutral"):
            component_subgames(count, targets, parts)
    for wrong in ([127], [127, 127], [255, 127 << 7], [126, (127 << 7) | 1],
                  [127 | (1 << 14), 127 << 7]):
        with pytest.raises(ValueError):
            component_subgames(16, targets, wrong)
    with pytest.raises(ValueError, match="crosses components"):
        component_subgames(16, [*targets, 129], parts)
    with pytest.raises(ValueError, match="strictly decrease"):
        component_subgames(2, [1, 2], [1, 2])


def test_small_component_sufficient_condition_at_every_small_legal_turn_parity():
    # Enumerate 17,472 disconnected families on up to six active cells, with
    # every available residual parity. Odd count means the preceding neutral
    # cell is already Maker-owned on an even original labelled board.
    for left_size, right_size in ((2, 2), (2, 3), (3, 3)):
        for left_family in range(1 << ((1 << left_size) - 1)):
            left = [e for e in range(1, 1 << left_size) if left_family >> (e - 1) & 1]
            for right_family in range(1 << ((1 << right_size) - 1)):
                right = [e << left_size for e in range(1, 1 << right_size)
                         if right_family >> (e - 1) & 1]
                targets = left + right
                for count in (left_size + right_size, 7, 8):
                    canonical = _validated_targets(count, targets)
                    parts = connected_components(canonical)
                    if len(parts) < 2:
                        continue
                    try:
                        games = component_subgames(count, canonical, parts)
                    except ValueError:
                        continue
                    if all(LocalGame(n, edges).safe() for n, edges in games):
                        game = LocalGame(count + count % 2, list(canonical))
                        assert game.safe((1 << count) if count % 2 else 0, 0)


def test_joint_nonpairing_defense_shared_child_dag_and_high_bit_partition(binaries):
    assert find_pairing(HARD, max_nodes=10000) is None
    cases = [(8, [*HARD, 192]), (12, HARD + shifted(HARD, 6)),
             (16, ODD + shifted(ODD, 7))]
    cycle = [7, 28, 112, 193]
    cases.append((64, [edge << (8 * i) for i in range(8) for edge in cycle]))
    for binary in binaries[:2]:
        answers = batch(binary, cases, pairing=0)
        for (size, targets), answer in zip(cases, answers, strict=True):
            certificate = check(size, targets, answer, True)
            assert certificate["component_leaves"]
            assert answer["component_safe_leaves"] >= 1
        double = answers[1]
        # Identical six-cell children share a single complete strategy DAG.
        assert double["component_cache_hits"] >= 1
        assert sum(row[0] == 12 for row in double["residual_component_leaves"]) == 1
        assert answers[2]["certificate_states"] == 2
        assert answers[3]["certificate_states"] == 2
        assert (255 << 56) in answers[3]["residual_component_leaves"][0][2]


def odd_component_certificate(size):
    targets = [edge << (7 * i) for i in range(3) for edge in ODD]
    canonical = _validated_targets(size, targets)
    family = _family(canonical)
    parts = list(connected_components(canonical))
    leaves = {}
    for move in sorted(set().union(*family)):
        after = _normalize(frozenset(edge - {move} for edge in family))
        if potential_safe(size - 1, after):
            continue
        pairs = find_pairing(after, max_nodes=10000)
        assert pairs is not None and verify_pairing(size - 1, after, pairs)
        leaves[size - 1, after] = [size - 1, list(after), [list(p) for p in pairs]]
    return targets, {"format": FORMAT, "size": size, "targets": targets, "defender": True,
                     "choices": [], "pairing_leaves": list(leaves.values()),
                     "component_leaves": [[size - 1, list(canonical), parts]]}


def test_odd_breaker_component_leaf_consumes_a_distinct_remaining_neutral():
    targets, certificate = odd_component_certificate(26)
    stats = {}
    assert replay_component_residual(26, targets, certificate, True, stats=stats) > 2
    assert stats["component_leaves"] == 1
    assert certificate["component_leaves"][0][0] == 25
    # Three odd supports require three distinct neutral cells. After Maker's
    # neutral move on a 24-cell board only two remain; no padding is invented.
    targets, invalid = odd_component_certificate(24)
    with pytest.raises(ValueError, match="insufficient real neutral"):
        replay_component_residual(24, targets, invalid, True)


def test_unsafe_unknown_large_and_unfunded_components_only_skip_the_sufficient_leaf(binaries):
    cases = [(8, [*HARD, 192]), (8, [3, 5, 6, 24, 40, 48])]
    tiny = batch(binaries[1], cases, components=1, pairing=0)
    for (size, targets), answer, safe in zip(cases, tiny, (True, False), strict=True):
        check(size, targets, answer, safe)
        assert answer["component_unknown_subgames"] > 0
    full = batch(binaries[1], cases, components=8192, pairing=0)
    assert full[1]["component_unsafe_subgames"] > 0
    check(8, cases[1][1], full[1], False)
    # A nine-active-cell connected part is deliberately outside the detector.
    large = [7 << (2 * i) for i in range(4)] + [3 << 9]
    answer = batch(binaries[1], [(12, large)], pairing=0, budget=1)[0]
    assert answer["status"] == "unknown" and answer["reason"] == "state_limit"
    assert answer["component_large_skipped"] == 1
    insufficient = ODD + shifted(ODD, 7)
    answer = batch(binaries[1], [(14, insufficient)], pairing=0, budget=1)[0]
    assert answer["status"] == "unknown" and answer["component_neutral_skipped"] == 1
    zero = batch(binaries[0], [(8, [*HARD, 192])], budget=0)[0]
    assert zero["status"] == "unknown" and "residual_choices" not in zero


def test_missing_child_choices_invalid_identity_cycles_and_unreachable_rows_are_rejected(binaries):
    targets = [*HARD, 192]
    certificate = check(8, targets, batch(binaries[1], [(8, targets)], pairing=0)[0], True)
    assert certificate["choices"]
    for key, value in (("size", 8.0), ("size", 10), ("targets", [1]),
                       ("defender", False), ("format", "old")):
        changed = copy.deepcopy(certificate)
        changed[key] = value
        with pytest.raises(ValueError):
            replay_component_residual(8, targets, changed, True)
    changed = copy.deepcopy(certificate)
    changed["choices"].pop()
    with pytest.raises(ValueError, match="missing residual proof choice"):
        replay_component_residual(8, targets, changed, True)
    changed = copy.deepcopy(certificate)
    changed["component_leaves"] += changed["component_leaves"]
    with pytest.raises(ValueError, match="duplicate"):
        replay_component_residual(8, targets, changed, True)
    changed = copy.deepcopy(certificate)
    changed["pairing_leaves"].append([4, [3, 12], [[0, 1], [2, 3]]])
    with pytest.raises(ValueError, match="unreachable"):
        replay_component_residual(8, targets, changed, True)
    bad = {"format": FORMAT, "size": 2, "targets": [1, 2], "defender": True,
           "choices": [], "pairing_leaves": [], "component_leaves": [[2, [1, 2], [1, 2]]]}
    with pytest.raises(ValueError, match="strictly decrease"):
        replay_component_residual(2, [1, 2], bad, True)
    attack = copy.deepcopy(certificate)
    attack["defender"] = False
    with pytest.raises(ValueError):
        replay_component_residual(8, targets, attack, False)


def test_attack_cannot_omit_the_opponents_real_neutral_move(binaries):
    targets = [3, 5]
    certificate = check(6, targets, batch(binaries[1], [(6, targets)])[0], False)
    row = next(row for row in certificate["choices"] if row[0] == 4 and row[1] == [1, 2])
    certificate["choices"].remove(row)
    with pytest.raises(ValueError, match="missing residual proof choice"):
        replay_component_residual(6, targets, certificate, False)


@pytest.mark.parametrize("setting", ["", "-1", "1000001", "false", "1.5", "+128", "128x"])
def test_invalid_native_component_budget_is_rejected(binaries, setting):
    result = subprocess.run([str(binaries[1])], input="8 1000 2 1 3\n", text=True,
                            capture_output=True, timeout=3,
                            env={**os.environ, "CONNECTPLAY_COMPONENT_STATES": setting})
    assert result.returncode == 2
    assert not result.stdout and not result.stderr
