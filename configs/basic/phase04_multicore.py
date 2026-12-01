#!/usr/bin/env python3
"""Run the Phase 04 deterministic multicore strong-scaling workload."""

import argparse
from pathlib import Path

import m5
from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.classic.private_l1_shared_l2_cache_hierarchy import (
    PrivateL1SharedL2CacheHierarchy,
)
from gem5.components.memory import SingleChannelDDR3_1600
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.exit_event import ExitEvent
from gem5.simulate.simulator import Simulator
from gem5.utils.requires import requires
from m5.objects import TaggedPrefetcher
from m5.params import NULL


class Phase04CacheHierarchy(PrivateL1SharedL2CacheHierarchy):
    """Phase 3 private L1/shared L2 hierarchy with selected prefetchers."""

    def __init__(self, *, l2_size: str):
        super().__init__(l1i_size="32KiB", l1d_size="32KiB", l2_size=l2_size)

    def incorporate_cache(self, board):
        super().incorporate_cache(board)
        for cache in self.l1icaches:
            cache.prefetcher = TaggedPrefetcher(degree=1)
            cache.prefetcher.on_inst = True
        self.l2cache.prefetcher = NULL


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--cores", type=int, choices=(1, 2, 4), required=True)
    parser.add_argument(
        "--pattern", choices=("sequential", "strided", "random"), required=True
    )
    parser.add_argument("--passes", type=int, default=3)
    parser.add_argument(
        "--l2-size", choices=("32KiB", "256KiB"), default="256KiB"
    )
    parser.add_argument("--release-file", type=Path, required=True)
    args = parser.parse_args()
    if args.passes <= 0:
        parser.error("--passes must be positive")
    return args


def main() -> None:
    args = parse_args()
    requires(isa_required=ISA.RISCV)

    binary_path = args.binary.expanduser().resolve()
    release_file = args.release_file.expanduser().resolve()
    if not binary_path.is_file():
        raise SystemExit(f"workload binary not found: {binary_path}")
    release_file.write_text("0", encoding="ascii")

    processor = SimpleProcessor(
        cpu_type=CPUTypes.O3, num_cores=args.cores, isa=ISA.RISCV, clk_freq="1GHz"
    )
    for core in processor.get_cores():
        cpu = core.get_simobject()
        if len(cpu.instQueues) != 1:
            raise SystemExit("phase04 requires one stock O3 instruction queue")
        cpu.instQueues[0].numEntries = 128
        cpu.LQEntries = 64
        cpu.numROBEntries = 384
        cpu.issueWidth = 8
        cpu.commitWidth = 8

    hierarchy = Phase04CacheHierarchy(l2_size=args.l2_size)
    board = SimpleBoard(
        clk_freq="1GHz",
        processor=processor,
        memory=SingleChannelDDR3_1600(size="256MiB"),
        cache_hierarchy=hierarchy,
    )
    board.readfile = str(release_file)
    binaries = [
        BinaryResource(local_path=str(binary_path), architecture=ISA.RISCV)
        for _ in range(args.cores)
    ]
    arguments = [
        [str(core_id), str(args.cores), args.pattern, str(args.passes)]
        for core_id in range(args.cores)
    ]
    board.set_se_multi_binary_workload(
        binaries=binaries,
        exit_on_work_items=True,
        arguments=arguments,
    )

    begin_count = 0
    end_count = 0

    def on_work_begin() -> bool:
        nonlocal begin_count
        begin_count += 1
        print(f"PHASE04_WORKBEGIN core_event={begin_count}/{args.cores}")
        if begin_count == args.cores:
            m5.stats.reset()
            start_tick = m5.curTick()
            release_file.write_text("1", encoding="ascii")
            print(
                f"PHASE04_ROI_BEGIN tick={start_tick} cores={args.cores} "
                f"pattern={args.pattern} l2={args.l2_size}"
            )
        return False

    def on_work_end() -> bool:
        nonlocal end_count
        end_count += 1
        print(f"PHASE04_WORKEND core_event={end_count}/{args.cores}")
        if end_count == args.cores:
            end_tick = m5.curTick()
            print(
                f"PHASE04_ROI_END tick={end_tick} cores={args.cores} "
                f"pattern={args.pattern} l2={args.l2_size}"
            )
            m5.stats.dump()
            return True
        return False

    simulator = Simulator(
        board=board,
        on_exit_event={
            ExitEvent.WORKBEGIN: on_work_begin,
            ExitEvent.WORKEND: on_work_end,
        },
        max_ticks=1_000_000_000,
    )
    simulator.run()
    cause = simulator.get_last_exit_event_cause()
    code = simulator.get_last_exit_event_code()
    print(f"Exiting @ tick {simulator.get_current_tick()} because {cause}; code={code}")
    if code != 0:
        raise SystemExit(code)
    if begin_count != args.cores or end_count != args.cores:
        raise SystemExit(
            f"incomplete ROI: workbegin={begin_count}, workend={end_count}, "
            f"expected={args.cores}"
        )
    if cause != "workend":
        raise SystemExit(f"simulation stopped before all workers reached WORKEND: {cause}")


if __name__ in ("__main__", "__m5_main__"):
    main()
