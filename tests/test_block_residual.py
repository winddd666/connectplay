"""Differential tests for residual games and their independently checked DAGs."""

import copy
import json
import shutil
import subprocess
import sys
from itertools import combinations, product
from pathlib import Path
from random import Random

import pytest

pytest.importorskip("z3")

from connectplay.block_native import NativeLocalGame
from connectplay.block_residual import FORMAT, ResidualLocalGame, replay_residual
from connectplay.block_search import LocalGame, SearchLimit, replay_local


@pytest.fixture(scope="module")
def binaries(tmp_path_factory):
    compiler = shutil.which("g++")
    if not compiler:
        pytest.skip("residual solver tests require g++")
    directory = tmp_path_factory.mktemp("residual")
    source = Path(__file__).resolve().parents[1] / "tools" / "local_game_residual.cpp"
    harness = directory / "partial.cpp"
    harness.write_text(
        '#define main residual_protocol_main\n'
        f'#include "{source}"\n'
        '#undef main\n'
        'int main() {\n'
        '  int size, count; Mask black, white;\n'
        '  while (std::cin >> size >> count >> black >> white) {\n'
        '    std::vector<Mask> targets(count);\n'
        '    for (auto& target : targets) std::cin >> target;\n'
        '    Game game(size, 1000000, targets);\n'
        '    std::cout << game.safe(black, white) << "\\n";\n'
        '  }\n'
        '}\n'
    )
    paths = []
    for name, code in (("oracle", source), ("partial", harness)):
        path = directory / name
        subprocess.run(
            [compiler, "-O2", "-std=c++20", "-Wall", "-Wextra", "-Werror",
             "-fsanitize=undefined", str(code), "-o", str(path)],
            check=True, capture_output=True, timeout=60,
        )
        paths.append(path)
    return tuple(paths)


def _batch(binary, cases, flag=2, budget=1_000_000):
    records = [" ".join(map(str, [size, budget, flag, len(ts), *ts])) for size, ts in cases]
    result = subprocess.run(
        [str(binary)], input="\n".join(records) + "\n", text=True,
        capture_output=True, check=True, timeout=90,
    )
    assert not result.stderr
    answers = [json.loads(row) for row in result.stdout.splitlines()]
    assert len(answers) == len(cases)
    return answers


def _certificate(size, targets, answer):
    assert answer["certificate_format"] == FORMAT
    return {"format": FORMAT, "size": size, "targets": targets,
            "defender": answer["status"] == "safe", "choices": answer["residual_choices"]}


def test_every_four_cell_hypergraph(binaries):
    # Every family of nonempty targets, including singletons, redundant
    # supersets and isolated board cells: 2**15 different labelled games.
    cases = [(4, [edge for edge in range(1, 16) if selection >> (edge - 1) & 1])
             for selection in range(1 << 15)]
    answers = _batch(binaries[0], cases)
    for (size, targets), answer in zip(cases, answers, strict=True):
        expected = LocalGame(size, targets).safe()
        assert answer["status"] == ("safe" if expected else "unsafe")
        checked = replay_residual(size, targets, _certificate(size, targets, answer), expected)
        assert checked == answer["certificate_states"]


def test_all_balanced_four_cell_intermediate_positions(binaries):
    # Check legal turn counts after arbitrary placements, not just root games.
    # In particular, distinct occupancies may leave identical live targets but
    # different numbers of neutral cells and different players to move.
    pool = [sum(1 << i for i in edge)
            for length in (2, 3) for edge in combinations(range(4), length)]
    states = []
    for ownership in product(range(3), repeat=4):
        black = sum(1 << i for i, owner in enumerate(ownership) if owner == 1)
        white = sum(1 << i for i, owner in enumerate(ownership) if owner == 2)
        if black.bit_count() - white.bit_count() in (0, 1):
            states.append((black, white))
    records, expected = [], []
    for selection in range(1 << len(pool)):
        targets = [edge for i, edge in enumerate(pool) if selection >> i & 1]
        game = LocalGame(4, targets)
        for black, white in states:
            records.append(" ".join(map(str, [4, len(targets), black, white, *targets])))
            expected.append(int(game.safe(black, white)))
    result = subprocess.run(
        [str(binaries[1])], input="\n".join(records) + "\n", text=True,
        capture_output=True, check=True, timeout=60,
    )
    assert not result.stderr
    assert list(map(int, result.stdout.splitlines())) == expected


def test_larger_games_and_both_certificate_formats(binaries):
    rng = Random(20260905)
    cases = []
    for size in (6, 8, 10, 12):
        for length in (2, 3, 4):
            pool = [sum(1 << i for i in edge) for edge in combinations(range(size), length)]
            for _ in range(6):
                cases.append((size, rng.sample(pool, rng.randint(1, min(12, len(pool))))))
    for (size, targets), answer in zip(cases, _batch(binaries[0], cases), strict=True):
        expected = LocalGame(size, targets, max_states=2_000_000).safe()
        assert answer["status"] == ("safe" if expected else "unsafe")
        assert replay_residual(size, targets, _certificate(size, targets, answer), expected) > 0
        # Preserve the native protocol and its existing, original-coordinate
        # checker as a genuinely different proof-validation path.
        native = NativeLocalGame(size, targets, max_states=2_000_000, binary=binaries[0])
        assert native.safe() == expected
        assert replay_local(size, targets, native.certificate(expected), expected) > 0


def test_neutral_moves_are_part_of_the_checked_dag(binaries):
    game = ResidualLocalGame(8, [15], binary=binaries[0])
    certificate = game.certificate(True)
    assert [7, [15], 0] in certificate["choices"]  # Black used a neutral cell.
    assert replay_residual(8, [15], certificate, True) > 0
    missing_neutral = copy.deepcopy(certificate)
    missing_neutral["choices"].remove([7, [15], 0])
    with pytest.raises(ValueError, match="missing residual"):
        replay_residual(8, [15], missing_neutral, True)


def test_tampered_residual_proofs_are_rejected(binaries):
    game = ResidualLocalGame(6, [7, 56], binary=binaries[0])
    certificate = game.certificate(True)
    assert replay_residual(6, [7, 56], certificate, True) > 0
    for key, value in (("size", 8), ("defender", False), ("targets", [1])):
        changed = copy.deepcopy(certificate)
        changed[key] = value
        with pytest.raises(ValueError, match="mismatch"):
            replay_residual(6, [7, 56], changed, True)
    changed = copy.deepcopy(certificate)
    changed["choices"][0][2] = 24
    with pytest.raises(ValueError, match="available cell"):
        replay_residual(6, [7, 56], changed, True)
    changed = copy.deepcopy(certificate)
    changed["choices"].append(changed["choices"][0])
    with pytest.raises(ValueError, match="duplicate"):
        replay_residual(6, [7, 56], changed, True)
    changed = copy.deepcopy(certificate)
    changed["choices"][0][1].append(changed["choices"][0][1][0])
    with pytest.raises(ValueError, match="noncanonical"):
        replay_residual(6, [7, 56], changed, True)


def test_unknown_and_wrong_side(binaries):
    with pytest.raises(SearchLimit):
        ResidualLocalGame(4, [3], 0, binary=binaries[0]).safe()
    with pytest.raises(SearchLimit):
        ResidualLocalGame(4, [3], 0, binary=binaries[0]).certificate(True)
    with pytest.raises(ValueError, match="wrong side"):
        ResidualLocalGame(4, [1], binary=binaries[0]).certificate(True)


@pytest.mark.parametrize("size", (26, 28, 30, 32))
def test_large_boards_with_sparse_known_components(binaries, size):
    # All added vertices are neutral. These small games have explicit pairing
    # defenses or immediate wins/forks, independently of neutral-cell count.
    locations = [0, 2, size - 5, size - 3, size - 2, size - 1]
    for small_targets in ([], [1], [3], [3, 5], [3, 12, 48], [7, 56]):
        targets = [sum(1 << locations[i] for i in range(6) if mask >> i & 1)
                   for mask in small_targets]
        expected = LocalGame(6, small_targets).safe()
        game = ResidualLocalGame(size, targets, binary=binaries[0])
        assert game.safe() == expected
        certificate = game.certificate(expected)
        assert replay_residual(size, targets, certificate, expected) > 0
        changed = copy.deepcopy(certificate)
        changed["size"] = size - 2
        with pytest.raises(ValueError, match="mismatch"):
            replay_residual(size, targets, changed, expected)


def test_32_cell_high_bits_and_original_coordinate_certificate(binaries):
    full = (1 << 32) - 1
    cases = [(32, [1 << 31]), (32, [full]), (32, [3, 3 << 30])]
    for (size, targets), answer in zip(cases, _batch(binaries[0], cases, flag=1), strict=True):
        expected = targets != [1 << 31]
        assert answer["status"] == ("safe" if expected else "unsafe")
        assert replay_local(size, targets, answer["choices"], expected) > 0
        if targets == [3, 3 << 30]:
            assert any(white & (1 << 31) for _, white, _ in answer["choices"])
        game = ResidualLocalGame(size, targets, binary=binaries[0])
        assert replay_residual(size, targets, game.certificate(expected), expected) > 0


def test_32_cell_input_boundaries(binaries):
    for size, target in (
        (32, 1 << 32), (32, -1), (32, 0), (30, 1 << 30),
        (32, "-18446744073709551615"), (32, "18446744073709551616"), (32, "3x"),
    ):
        result = subprocess.run(
            [str(binaries[0])], input=f"{size} 1000 2 1 {target}\n", text=True,
            capture_output=True, timeout=10,
        )
        assert result.returncode == 2
        assert not result.stderr
    with pytest.raises(ValueError, match="at most 32"):
        ResidualLocalGame(34, [3], binary=binaries[0])
    # The old native wrapper remains deliberately limited to 24 cells.
    with pytest.raises(ValueError, match="at most 24"):
        NativeLocalGame(32, [3], binary=binaries[0])


def test_large_frontier_mapping_and_coverage_runner(binaries, tmp_path):
    # A small synthetic archive checks provenance without making this test
    # depend on the many historical research files outside the package.
    tools = Path(__file__).resolve().parents[1] / "tools"
    records, unknown = [], []
    for area, count, width in ((28, 20, 4), (30, 30, 5), (32, 20, 4)):
        for phase in range(count):
            tiling = {"width": width, "profile": [0] * (area // width),
                      "signs": [1, -1], "phases": [0, phase],
                      "column_period": 1, "shared": False}
            record = {"case_index": len(records), "k": 7, "tiling": tiling,
                      "status": "unknown_local_budget"}
            records.append(record)
            unknown.append({**record, "area": area, "batch": "larger",
                            "max_local_states": 10000})
    aggregate, archive_path = tmp_path / "aggregate.json", tmp_path / "legacy.jsonl"
    aggregate.write_text(json.dumps({"unknown_templates": unknown}))
    archive_path.write_text("\n".join(map(json.dumps, records)) + "\n")
    frontier = tmp_path / "frontier.json"
    prepare = [sys.executable, str(tools / "prepare_large_area_frontier.py"), str(frontier),
               "--aggregate", str(aggregate), "--archive", str(archive_path)]
    subprocess.run(prepare, check=True, capture_output=True, timeout=30)
    subprocess.run([*prepare, "--verify"], check=True, capture_output=True, timeout=30)
    correct = frontier.read_text()
    altered = json.loads(correct)
    altered["cases"][0]["parent"]["legacy_case_index"] = 999
    frontier.write_text(json.dumps(altered))
    assert subprocess.run([*prepare, "--verify"], capture_output=True, timeout=30).returncode != 0
    frontier.write_text(correct)

    first, second = tmp_path / "first", tmp_path / "second"
    command = [sys.executable, str(tools / "search_large_area_coverage.py"), str(frontier),
               str(first), "--case-index", "0", "--native", str(binaries[0]),
               "--seconds", "5", "--max-states", "10000", "--max-rounds", "2",
               "--skip-unresolved", "--candidate-mode", "improve"]
    subprocess.run(command, check=True, capture_output=True, timeout=30)
    summary = json.loads((first / "summary.json").read_text())
    assert summary["covered"] > 0
    assert json.loads((first / "verification.json").read_text())["verified"]
    command[3] = str(second)
    command[command.index("--max-rounds") + 1] = "0"
    command.extend(["--resume", str(first / "result.json.gz")])
    subprocess.run(command, check=True, capture_output=True, timeout=30)
    assert json.loads((second / "summary.json").read_text())["covered"] == summary["covered"]
