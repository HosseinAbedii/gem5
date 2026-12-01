#!/usr/bin/env python3
"""Run the workspace memory benchmark through a classic two-level cache.

Example (from the workspace root)::

    scripts/build_benchmark.sh riscv64
    gem5/build/RISCV/gem5.opt configs/basic/cache_validation.py \
        --isa riscv --binary benchmarks/binaries/riscv64/memory_bench
"""

import argparse
from pathlib import Path

from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.classic.private_l1_shared_l2_cache_hierarchy import (
    PrivateL1SharedL2CacheHierarchy,
)
from gem5.components.memory import SingleChannelDDR3_1600
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.simulator import Simulator
from gem5.utils.requires import requires
from m5.objects import TaggedPrefetcher
from m5.params import NULL


class SelectivePrefetchCacheHierarchy(PrivateL1SharedL2CacheHierarchy):
    """Retain prefetching at the selected levels and optionally change L1I."""

    def __init__(
        self, *, enabled_levels, l1i_on_inst=False, l1i_next_line=False, **kwargs
    ):
        super().__init__(**kwargs)
        self._enabled_levels = enabled_levels
        self._l1i_on_inst = l1i_on_inst
        self._l1i_next_line = l1i_next_line

    def incorporate_cache(self, board):
        super().incorporate_cache(board)
        caches_by_level = {
            "L1I": self.l1icaches,
            "L1D": self.l1dcaches,
            "L2": (self.l2cache,),
        }
        for level, caches in caches_by_level.items():
            if level not in self._enabled_levels:
                for cache in caches:
                    cache.prefetcher = NULL
        if self._l1i_on_inst:
            for cache in self.l1icaches:
                if self._l1i_next_line:
                    # Tagged with degree one proposes the immediately next line.
                    cache.prefetcher = TaggedPrefetcher(degree=1)
                cache.prefetcher.on_inst = True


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
        required=True,
        help="static memory_bench executable built for the selected ISA",
    )
    size = parser.add_mutually_exclusive_group()
    size.add_argument(
        "--mib",
        type=int,
        default=2,
        help="working-set size in MiB (default: 2)",
    )
    size.add_argument(
        "--kib",
        type=int,
        help="working-set size in KiB",
    )
    parser.add_argument(
        "--passes",
        type=int,
        default=3,
        help="full sequential reads after initialization (default: 3)",
    )
    parser.add_argument(
        "--l1d-size",
        choices=("16KiB", "32KiB"),
        default="32KiB",
        help="private L1 data-cache capacity (default: 32KiB)",
    )
    prefetch = parser.add_mutually_exclusive_group()
    prefetch.add_argument(
        "--no-prefetch",
        action="store_true",
        help="disable hardware prefetching in L1I, L1D, and L2",
    )
    prefetch.add_argument(
        "--prefetch-only",
        choices=("L1I", "L1D", "L2"),
        help="retain the stock hardware prefetcher at only this cache level",
    )
    prefetch.add_argument(
        "--hybrid-prefetch",
        action="store_true",
        help="enable instruction Next-Line in L1I and retain Stride in L1D and L2",
    )
    parser.add_argument(
        "--l1i-on-inst",
        action="store_true",
        help="let the L1I prefetcher observe instruction fetches (requires --prefetch-only L1I)",
    )
    parser.add_argument(
        "--l1i-next-line",
        action="store_true",
        help="use a one-line Tagged prefetcher (requires --prefetch-only L1I --l1i-on-inst)",
    )
    hybrid_overrides = parser.add_mutually_exclusive_group()
    hybrid_overrides.add_argument(
        "--no-l1i-prefetch",
        action="store_true",
        help="disable the L1I prefetcher in the hybrid mode",
    )
    hybrid_overrides.add_argument(
        "--no-l1d-prefetch",
        action="store_true",
        help="disable the L1D prefetcher in the hybrid mode",
    )
    hybrid_overrides.add_argument(
        "--no-l2-prefetch",
        action="store_true",
        help="disable the L2 prefetcher in the hybrid mode",
    )
    parser.add_argument(
        "--access-pattern",
        choices=("sequential", "strided", "random"),
        help="access pattern for the ROI benchmark; omit for the original benchmark",
    )
    parser.add_argument(
        "--cpu",
        choices=("timing", "minor", "o3"),
        default="timing",
        help="CPU model (default: timing)",
    )
    parser.add_argument(
        "--o3-iq-entries",
        type=int,
        help="override entries in the stock single O3 instruction queue",
    )
    parser.add_argument(
        "--o3-lq-entries",
        type=int,
        help="override the number of O3 load queue entries",
    )
    parser.add_argument(
        "--o3-rob-entries",
        type=int,
        help="override the number of O3 reorder-buffer entries",
    )
    parser.add_argument(
        "--o3-issue-width",
        type=int,
        help="override the number of instructions O3 can issue per cycle",
    )
    parser.add_argument(
        "--o3-commit-width",
        type=int,
        help="override the number of instructions O3 can commit per cycle",
    )
    args = parser.parse_args()
    if args.o3_commit_width is not None and (
        args.cpu != "o3" or args.o3_commit_width <= 0
    ):
        parser.error("--o3-commit-width requires --cpu o3 and a positive width")
    if args.o3_issue_width is not None and (
        args.cpu != "o3" or args.o3_issue_width <= 0
    ):
        parser.error("--o3-issue-width requires --cpu o3 and a positive width")
    if args.o3_rob_entries is not None and (args.cpu != "o3" or args.o3_rob_entries <= 0):
        parser.error("--o3-rob-entries requires --cpu o3 and a positive size")
    if args.o3_lq_entries is not None and (args.cpu != "o3" or args.o3_lq_entries <= 0):
        parser.error("--o3-lq-entries requires --cpu o3 and a positive size")
    if args.o3_iq_entries is not None and (args.cpu != "o3" or args.o3_iq_entries <= 0):
        parser.error("--o3-iq-entries requires --cpu o3 and a positive size")
    if args.access_pattern and args.kib not in (8, 24, 64):
        parser.error("--access-pattern requires --kib 8, 24 or 64")
    if args.no_l1i_prefetch and not args.hybrid_prefetch:
        parser.error("--no-l1i-prefetch requires --hybrid-prefetch")
    if args.no_l1d_prefetch and not args.hybrid_prefetch:
        parser.error("--no-l1d-prefetch requires --hybrid-prefetch")
    if args.no_l2_prefetch and not args.hybrid_prefetch:
        parser.error("--no-l2-prefetch requires --hybrid-prefetch")
    if args.mib <= 0:
        parser.error("--mib must be greater than zero")
    if args.kib is not None and args.kib <= 0:
        parser.error("--kib must be greater than zero")
    if args.passes <= 0:
        parser.error("--passes must be greater than zero")
    if args.l1i_on_inst and args.prefetch_only != "L1I":
        parser.error("--l1i-on-inst requires --prefetch-only L1I")
    if args.l1i_next_line and not args.l1i_on_inst:
        parser.error("--l1i-next-line requires --prefetch-only L1I --l1i-on-inst")
    return args


def main() -> None:
    args = parse_args()
    isa = ISA.ARM if args.isa == "arm" else ISA.RISCV
    requires(isa_required=isa)

    binary_path = args.binary.expanduser().resolve()
    if not binary_path.is_file():
        raise SystemExit(f"workload binary not found: {binary_path}")

    cache_sizes = dict(l1i_size="32KiB", l1d_size=args.l1d_size, l2_size="256KiB")
    if args.hybrid_prefetch:
        levels = []
        if not args.no_l1i_prefetch:
            levels.append("L1I")
        if not args.no_l1d_prefetch:
            levels.append("L1D")
        if not args.no_l2_prefetch:
            levels.append("L2")
        hierarchy = SelectivePrefetchCacheHierarchy(
            enabled_levels=levels,
            l1i_on_inst=not args.no_l1i_prefetch,
            l1i_next_line=not args.no_l1i_prefetch,
            **cache_sizes,
        )
    elif args.no_prefetch or args.prefetch_only is not None:
        hierarchy = SelectivePrefetchCacheHierarchy(
            enabled_levels=(args.prefetch_only,) if args.prefetch_only else (),
            l1i_on_inst=args.l1i_on_inst,
            l1i_next_line=args.l1i_next_line,
            **cache_sizes,
        )
    else:
        hierarchy = PrivateL1SharedL2CacheHierarchy(**cache_sizes)
    processor = SimpleProcessor(
        cpu_type=CPUTypes(args.cpu), num_cores=1, isa=isa, clk_freq="1GHz"
    )
    if args.o3_iq_entries is not None:
        queues = processor.get_cores()[0].get_simobject().instQueues
        if len(queues) != 1:
            raise SystemExit("--o3-iq-entries requires the stock single O3 IQ")
        queues[0].numEntries = args.o3_iq_entries
    if args.o3_lq_entries is not None:
        processor.get_cores()[0].get_simobject().LQEntries = args.o3_lq_entries
    if args.o3_rob_entries is not None:
        processor.get_cores()[0].get_simobject().numROBEntries = args.o3_rob_entries
    if args.o3_issue_width is not None:
        processor.get_cores()[0].get_simobject().issueWidth = args.o3_issue_width
    if args.o3_commit_width is not None:
        processor.get_cores()[0].get_simobject().commitWidth = args.o3_commit_width
    board = SimpleBoard(
        clk_freq="1GHz",
        processor=processor,
        memory=SingleChannelDDR3_1600(size="256MiB"),
        cache_hierarchy=hierarchy,
    )
    workload_size = [str(args.mib)] if args.kib is None else ["--kib", str(args.kib)]
    workload_args = [*workload_size, str(args.passes)]
    if args.access_pattern:
        workload_args.append(args.access_pattern)
    board.set_se_binary_workload(
        BinaryResource(local_path=str(binary_path), architecture=isa),
        arguments=workload_args,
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
