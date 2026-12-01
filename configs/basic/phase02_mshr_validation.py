#!/usr/bin/env python3
"""Run the Phase 02 ROI workload with a selected L1D MSHR capacity.

This additive experiment reuses the established Phase 02 cache hierarchy
implementation and keeps its selected prefetch baseline unchanged.
"""

import argparse
import importlib.util
from pathlib import Path

from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.memory import SingleChannelDDR3_1600
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.simulator import Simulator
from gem5.utils.requires import requires


# Reuse the Phase 02 implementation without changing its shared config.
_baseline_path = Path(__file__).with_name("cache_validation.py")
_spec = importlib.util.spec_from_file_location("phase02_cache_validation", _baseline_path)
if _spec is None or _spec.loader is None:
    raise SystemExit(f"cannot load Phase 02 cache config: {_baseline_path}")
_baseline = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(_baseline)
SelectivePrefetchCacheHierarchy = _baseline.SelectivePrefetchCacheHierarchy


class MSHRCacheHierarchy(SelectivePrefetchCacheHierarchy):
    """Set only the private L1D MSHR capacity after the caches are created."""

    def __init__(self, *, l1d_mshrs: int, **kwargs):
        super().__init__(**kwargs)
        self._l1d_mshrs = l1d_mshrs

    def incorporate_cache(self, board):
        super().incorporate_cache(board)
        if len(self.l1dcaches) != 1:
            raise SystemExit("expected exactly one private L1D cache")
        self.l1dcaches[0].mshrs = self._l1d_mshrs


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--binary", type=Path, required=True)
    parser.add_argument("--pattern", choices=("sequential", "strided", "random"), required=True)
    parser.add_argument("--mshrs", type=int, choices=(8, 16, 32), required=True)
    parser.add_argument("--cpu", choices=("timing", "o3"), default="timing")
    args = parser.parse_args()

    isa = ISA.RISCV
    requires(isa_required=isa)
    binary = args.binary.expanduser().resolve()
    if not binary.is_file():
        raise SystemExit(f"workload binary not found: {binary}")

    # Phase 02's selected baseline: Next-Line in L1I, Stride in L1D,
    # no L2 prefetcher; all cache sizes and memory settings stay fixed.
    hierarchy = MSHRCacheHierarchy(
        l1d_mshrs=args.mshrs,
        enabled_levels=("L1I", "L1D"),
        l1i_on_inst=True,
        l1i_next_line=True,
        l1i_size="32KiB",
        l1d_size="32KiB",
        l2_size="256KiB",
    )
    processor = SimpleProcessor(
        cpu_type=CPUTypes(args.cpu), num_cores=1, isa=isa, clk_freq="1GHz"
    )
    board = SimpleBoard(
        clk_freq="1GHz",
        processor=processor,
        memory=SingleChannelDDR3_1600(size="256MiB"),
        cache_hierarchy=hierarchy,
    )
    print(
        f"MSHR sweep: cpu={args.cpu}, L1D.mshrs={args.mshrs}, "
        f"pattern={args.pattern}, working_set=64KiB, passes=3"
    )

    board.set_se_binary_workload(
        BinaryResource(local_path=str(binary), architecture=isa),
        arguments=["--kib", "64", "3", args.pattern],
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