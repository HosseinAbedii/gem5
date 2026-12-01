#!/usr/bin/env python3
"""Run a small SE workload on a gem5 standard-library SimpleBoard.

The default workload is the downloaded RISC-V hello resource when available,
or the RISC-V hello executable distributed with the classroom. Use ``--isa arm --binary PATH`` for an ARM64
binary. The selected binary must match both the requested ISA and gem5 build.

Example (from the workspace root)::

    gem5/build/RISCV/gem5.opt configs/basic/hello.py
    gem5/build/ARM/gem5.opt configs/basic/hello.py --isa arm --binary /path/to/hello
"""

import argparse
from pathlib import Path

from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.classic.no_cache import NoCache
from gem5.components.memory import SingleChannelDDR3_1600
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.simulator import Simulator
from gem5.utils.requires import requires


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--isa",
        choices=("arm", "riscv"),
        default="riscv",
        help="workload ISA; must match the gem5 build (default: riscv)",
    )
    parser.add_argument(
        "--binary",
        type=Path,
        help=(
            "local static workload binary; defaults to a course RISC-V hello binary"
        ),
    )
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    isa = ISA.ARM if args.isa == "arm" else ISA.RISCV
    requires(isa_required=isa)

    workspace_root = Path(__file__).resolve().parents[2]
    binary_path = args.binary
    if binary_path is None:
        if args.isa != "riscv":
            raise SystemExit("--binary is required when --isa=arm")
        binary_path = workspace_root / "benchmarks" / "binaries" / "riscv-hello"
        if not binary_path.is_file():
            binary_path = workspace_root / "student_lab" / "bin" / "hello"

    binary_path = binary_path.expanduser().resolve()
    if not binary_path.is_file():
        raise SystemExit(f"workload binary not found: {binary_path}")

    board = SimpleBoard(
        clk_freq="1GHz",
        processor=SimpleProcessor(
            cpu_type=CPUTypes.TIMING,
            num_cores=1,
            isa=isa,
            clk_freq="1GHz",
        ),
        memory=SingleChannelDDR3_1600(size="256MiB"),
        cache_hierarchy=NoCache(),
    )
    board.set_se_binary_workload(
        BinaryResource(local_path=str(binary_path), architecture=isa)
    )

    simulator = Simulator(board=board)
    simulator.run()
    cause = simulator.get_last_exit_event_cause()
    code = simulator.get_last_exit_event_code()
    print(f"Exiting @ tick {simulator.get_current_tick()} because {cause}; code={code}")
    if code:
        raise SystemExit(code)


if __name__ in ("__main__", "__m5_main__"):
    main()
