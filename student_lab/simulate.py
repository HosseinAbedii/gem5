"""gem5 entry point. The host runner has already validated the case JSON."""
import json
import math
import os
import runpy
import sys
from pathlib import Path

import m5
from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.classic.caches.l2cache import L2Cache
from gem5.components.cachehierarchies.classic.no_cache import NoCache
from gem5.components.memory import SingleChannelDDR3_1600
from gem5.components.memory.memory import ChanneledMemory
from gem5.components.memory.dram_interfaces.ddr3 import DDR3_1600_8x8, DDR3_2133_8x8
from gem5.components.memory.dram_interfaces.ddr4 import DDR4_2400_8x8
from gem5.components.processors.base_cpu_core import BaseCPUCore
from gem5.components.processors.base_cpu_processor import BaseCPUProcessor
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.simulator import Simulator
from gem5.utils.requires import requires
from m5.objects import Cache, FIFORP, L2XBar, LocalBP, RandomRP, RiscvNonCachingSimpleCPU, TAGE, TournamentBP
from m5.params import AddrRange, NULL

ROOT = Path(__file__).resolve().parent
COURSE = ROOT / "course"
CONFIG_DIR = COURSE if COURSE.is_dir() else ROOT.parent / "configs/basic"
sys.path.insert(0, str(CONFIG_DIR))
sys.path.insert(0, str(ROOT))
from cache_validation import SelectivePrefetchCacheHierarchy
from catalog import BINARIES


class ClassroomCache(SelectivePrefetchCacheHierarchy):
    def __init__(self, p):
        self._settings = p
        profile = p["prefetch"]
        levels = {
            "none": (), "i": ("L1I",), "d": ("L1D",), "l2": ("L2",),
            "id": ("L1I", "L1D"), "il2": ("L1I", "L2"), "dl2": ("L1D", "L2"),
            "all": ("L1I", "L1D", "L2"), "stock": ("L1I", "L1D", "L2"),
            "stride_i": ("L1I",), "stride_inst": ("L1I",),
        }[profile]
        next_line = "L1I" in levels and profile not in ("stock", "stride_i", "stride_inst")
        super().__init__(enabled_levels=levels, l1i_on_inst=next_line or profile == "stride_inst", l1i_next_line=next_line,
                         l1i_size=f"{p['l1i_kib']}KiB", l1d_size=f"{p['l1d_kib']}KiB",
                         l2_size=f"{p['l2_kib'] // p['banks']}KiB", l1d_assoc=p["assoc"], l2_assoc=p["l2_assoc"])

    def incorporate_cache(self, board):
        super().incorporate_cache(board)
        p = self._settings
        for cache in self.l1dcaches:
            cache.mshrs = p["mshrs"]
            cache.write_buffers = p["write_buffers"]
            cache.tag_latency = p["tag_cycles"]
            cache.data_latency = p["data_cycles"]
            cache.sequential_access = p["access"] == "sequential"
            if p["replacement"] != "lru":
                cache.replacement_policy = {"fifo": FIFORP, "random": RandomRP}[p["replacement"]]()
        l3_enabled = p.get("l3_kib", 0) > 0
        if p["banks"] > 1:
            bits = int(math.log2(p["banks"]))
            bank_kib = p["l2_kib"] // p["banks"]
            # Stripe above every bank's set index so all physical sets are used.
            stripe_bit = int(math.log2(bank_kib * 1024 // self._l2_assoc))
            self.extra_l2 = [L2Cache(size=f"{bank_kib}KiB", assoc=self._l2_assoc)
                             for _ in range(p["banks"] - 1)]
        if l3_enabled:
            cycles = p.get("l3_cycles", 24)
            self.l3bus = L2XBar()
            self.l3cache = Cache(size=f"{p['l3_kib']}KiB", assoc=p.get("l3_assoc", 16),
                                 tag_latency=cycles, data_latency=cycles, response_latency=cycles,
                                 mshrs=p.get("l3_mshrs", 32), tgts_per_mshr=12,
                                 addr_ranges=board.mem_ranges, prefetcher=NULL)
            replacement = p.get("l3_replacement", "lru")
            if replacement != "lru":
                self.l3cache.replacement_policy = {"fifo": FIFORP, "random": RandomRP}[replacement]()
            self.l3bus.mem_side_ports = self.l3cache.cpu_side
            # Reserve input zero for the primary L2 before appending more banks.
            self.l2cache.mem_side.splice(self.l3bus.cpu_side_ports[0], self.l3cache.mem_side)
        if p["banks"] > 1:
            for idx, bank in enumerate([self.l2cache, *self.extra_l2]):
                bank.addr_ranges = [AddrRange(r.start, end=r.end, intlvBits=bits,
                                              intlvHighBit=stripe_bit + bits - 1, intlvMatch=idx)
                                    for r in board.mem_ranges]
                if idx:
                    if "L2" not in self._enabled_levels:
                        bank.prefetcher = NULL
                    self.l2bus.mem_side_ports = bank.cpu_side
                    if l3_enabled:
                        self.l3bus.cpu_side_ports = bank.mem_side
                    else:
                        self.membus.cpu_side_ports = bank.mem_side


def main():
    case = json.loads(Path(sys.argv[1]).read_text())
    lesson, work, p = case["lesson"], case["workload"], case["parameters"]
    name = BINARIES[work]
    elf = Path(os.environ.get("GEM5LAB_GUEST_DIR", ROOT / "bin")) / name
    if work == "coherence":
        from ruby_sim import run_coherence
        run_coherence(p, elf)
        return
    if work == "parallel_roi":
        config = CONFIG_DIR / "phase04_multicore.py"
        sys.argv = [str(config), "--binary", str(elf), "--cores", str(p["cores"]),
                    "--passes", str(p["passes"]), "--pattern", p["pattern"],
                    "--l2-size", f"{p['l2_kib']}KiB", "--release-file", str(Path(m5.options.outdir)/"release.flag")]
        runpy.run_path(str(config), run_name="__m5_main__")
        return
    requires(isa_required=ISA.RISCV)
    freq = f"{p['clock_mhz']}MHz"
    profile = case.get("processor")
    if profile or p["cpu"] == "noncaching":
        cls = getattr(m5.objects, profile["simobject"]) if profile else RiscvNonCachingSimpleCPU
        cores = [BaseCPUCore(core=cls(cpu_id=i), isa=ISA.RISCV) for i in range(p["cores"])]
        processor = BaseCPUProcessor(cores=cores, clk_freq=freq)
        if profile:
            print("LAB_PROCESSOR_CLASS " + ",".join(type(w.get_simobject()).__name__ for w in cores), flush=True)
    else:
        processor = SimpleProcessor(cpu_type=CPUTypes(p["cpu"]), num_cores=p["cores"], isa=ISA.RISCV, clk_freq=freq)
    if p["cpu"] in ("atomic", "noncaching"):
        for wrapper in processor.get_cores():
            wrapper.get_simobject().width = p["atomic_width"]
    if profile:
        for wrapper in processor.get_cores():
            for attr, value in profile["native"].items():
                setattr(wrapper.get_simobject(), attr, value)
    if p["cpu"] == "minor" and (profile or lesson in ("minor_pipeline", "cpu", "processes")):
        for wrapper in processor.get_cores():
            core = wrapper.get_simobject()
            core.fetch2ToDecodeForwardDelay = p["fetch_delay"]
            core.decodeToExecuteForwardDelay = p["decode_delay"]
            core.decodeInputWidth = p["minor_width"]
    if p["cpu"] == "o3":
        for wrapper in processor.get_cores():
            core = wrapper.get_simobject()
            core.instQueues[0].numEntries = p["iq"]
            core.LQEntries, core.numROBEntries = p["lq"], p["rob"]
            core.issueWidth, core.commitWidth = p["issue_width"], p["commit_width"]
            if profile or lesson in ("branch", "cpu", "processes"):
                core.branchPred.conditionalBranchPred = {
                    "local": LocalBP, "tournament": TournamentBP, "tage": TAGE}[p["predictor"]]()
    hierarchy = NoCache() if work == "hello" or p["cpu"] == "noncaching" else ClassroomCache(p)
    if lesson in ("ram", "cache_workshop", "l3"):
        dram = {"ddr3_1600": DDR3_1600_8x8, "ddr3_2133": DDR3_2133_8x8, "ddr4_2400": DDR4_2400_8x8}[p["dram_type"]]
        memory = ChanneledMemory(dram, p["mem_channels"], max(64, p["cache_line_b"]), size=f"{p['ram_mib']}MiB")
        for interface in memory.get_mem_interfaces():
            interface.page_policy = p["page_policy"]
    else:
        memory = SingleChannelDDR3_1600(size="256MiB")
    board = SimpleBoard(clk_freq=freq, processor=processor, memory=memory, cache_hierarchy=hierarchy)
    board.cache_line_size = p["cache_line_b"]
    binary = BinaryResource(local_path=str(elf), architecture=ISA.RISCV)
    if work == "processes":
        ranks = range(p["cores"])
        board.set_se_multi_binary_workload([binary] * p["cores"],
            arguments=[[work, str(p["cores"]), str(i), str(p["data_kib"]), str(p["passes"])] for i in ranks],
            stdout_files=[Path(m5.options.outdir) / f"worker-{i}.txt" for i in ranks])
    else:
        args = []
        if work == "threads":
            args = [work, str(p["cores"]), "0", str(p["data_kib"]), str(p["passes"])]
        elif work == "memory_total":
            args = ["--kib", str(p["working_kib"]), str(p["passes"])]
        elif work == "roi":
            args = ["--kib", str(p["data_kib"]), str(p["passes"]), p["pattern"]]
        board.set_se_binary_workload(binary, arguments=args)
    # A stable guest argv[0] keeps its initial stack independent of the host's
    # installation path. The ROI name has the archived benchmark's byte length.
    guest_name = "/opt/gem5-classroom/advanced-computer-architecture/phase02/cache/benchmark/" + name
    for wrapper in processor.get_cores():
        proc = wrapper.get_simobject().workload[0]
        proc.cmd = [guest_name, *list(proc.cmd)[1:]]
        proc.cwd = "/"
    if len(sys.argv) == 3:
        # Flush DRAMPower's buffered commands just before the guest resets stats.
        m5.stats.schedEvent(True, False, int(sys.argv[2]), 0)
    sim = Simulator(board=board)
    sim.run()
    cause, code = sim.get_last_exit_event_cause(), sim.get_last_exit_event_code()
    print(f"LAB_EXIT code={code} tick={sim.get_current_tick()} cause={cause}", flush=True)
    if code or cause != "exiting with last active thread context":
        raise SystemExit(code or 1)


if __name__ in ("__main__", "__m5_main__"):
    main()

