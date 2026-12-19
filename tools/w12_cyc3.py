"""Build, solve, or replay the W12_TRUE cyclic L=3 White strategy certificate."""

import argparse
import subprocess
from pathlib import Path

from connectplay.w12_cyclic import edges, orbits

ROOT = Path(__file__).resolve().parents[1]
SOURCE = ROOT / "tools/w12_cyc3_cert.cpp"


def input_text(length: int = 3) -> str:
    es = edges(length)
    lines = [f"{length} 64 {len(es)}"]
    lines.extend(f"{len(e)} " + " ".join(map(str, e)) for e in es)
    reps = orbits(length)
    lines.append(str(len(reps)))
    lines.extend(f"{r} -1" for r in reps)
    return "\n".join(lines) + "\n"


def build(binary: Path) -> Path:
    if not binary.exists() or binary.stat().st_mtime < SOURCE.stat().st_mtime:
        subprocess.run(
            [
                "g++",
                "-O2",
                "-std=c++20",
                "-Wall",
                "-Wextra",
                "-Werror",
                "-pthread",
                str(SOURCE),
                "-o",
                str(binary),
            ],
            check=True,
        )
    return binary


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["input", "solve", "verify"])
    parser.add_argument("table", nargs="?", type=Path)
    parser.add_argument("--threads", type=int, default=1)
    parser.add_argument("--binary", type=Path, default=Path("/tmp/w12_cyc3_cert"))
    parser.add_argument("--used-out", type=Path)
    args = parser.parse_args()
    data = input_text()
    if args.mode == "input":
        print(data, end="")
        return 0
    if args.table is None:
        parser.error("solve/verify require an override table path")
    binary = build(args.binary)
    if args.used_out is not None and args.mode != "verify":
        parser.error("--used-out requires verify")
    command = [str(binary), args.mode, str(args.threads), str(args.table)]
    if args.used_out is not None:
        command.append(str(args.used_out))
    return subprocess.run(command, input=data, text=True, check=False).returncode


if __name__ == "__main__":
    raise SystemExit(main())
