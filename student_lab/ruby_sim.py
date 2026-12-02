"""Ruby MI coherence over Garnet, with one real RISC-V process per core."""
from pathlib import Path

import m5
from m5.objects import RubyPortProxy, RubySequencer, RubySystem
from gem5.components.boards.simple_board import SimpleBoard
from gem5.components.cachehierarchies.ruby.mi_example_cache_hierarchy import MIExampleCacheHierarchy
from gem5.components.cachehierarchies.ruby.caches.mi_example.directory import Directory
from gem5.components.cachehierarchies.ruby.caches.mi_example.l1_cache import L1Cache
from gem5.components.memory import SingleChannelDDR3_1600
from gem5.components.processors.cpu_types import CPUTypes
from gem5.components.processors.simple_processor import SimpleProcessor
from gem5.isas import ISA
from gem5.resources.resource import BinaryResource
from gem5.simulate.exit_event import ExitEvent
from gem5.simulate.simulator import Simulator

from coherence import PAGE_PHYS, PAGE_VIRT
from garnet_fabric import ClassroomGarnetNetwork


class CoherenceHierarchy(MIExampleCacheHierarchy):
    def __init__(self, topology, link_cycles):
        super().__init__(size="32KiB", assoc=8)
        self._topology = topology
        self._link_cycles = link_cycles

    def incorporate_cache(self, board):
        self._reset_version_numbers()
        self.ruby_system = ruby = RubySystem(number_of_virtual_networks=5)
        ruby.network = net = ClassroomGarnetNetwork(ruby, self._topology, self._link_cycles)
        net.number_of_virtual_networks = 5
        processor = board.get_processor()
        clock = processor.get_clock_domain()
        line = board.get_cache_line_size()
        caches = []
        for rank, core in enumerate(processor.get_cores()):
            cache = L1Cache(self._size, self._assoc, net, core, line, ISA.RISCV, clock)
            cache.ruby_system = ruby
            cache.sequencer = RubySequencer(version=rank, dcache=cache.cacheMemory,
                                            clk_domain=clock, ruby_system=ruby)
            core.connect_icache(cache.sequencer.in_ports)
            core.connect_dcache(cache.sequencer.in_ports)
            core.connect_walker_ports(cache.sequencer.in_ports, cache.sequencer.in_ports)
            core.connect_interrupt()
            caches.append(cache)
        ruby.controllers = caches
        directories = []
        for address_range, port in board.get_mem_ports():
            directory = Directory(net, line, address_range, port)
            directory.ruby_system = ruby
            directories.append(directory)
        ruby.directory_controllers = directories
        ruby.num_of_sequencers = len(caches)
        net.connectControllers(caches + directories)
        ruby.sys_port_proxy = RubyPortProxy(ruby_system=ruby)
        board.connect_system_port(ruby.sys_port_proxy.in_ports)


class CoherenceBoard(SimpleBoard):
    def _post_instantiate(self):
        super()._post_instantiate()
        # Separate SE processes share just this cacheable page. Their small
        # binaries and stacks are allocated at the low end of the 256 MiB RAM.
        for core in self.get_processor().get_cores():
            process = core.get_simobject().workload[0]
            process.map(PAGE_VIRT, PAGE_PHYS, 4096, True)


def run_coherence(p, elf):
    count = p["cores"]
    freq = f"{p['clock_mhz']}MHz"
    board = CoherenceBoard(clk_freq=freq,
        processor=SimpleProcessor(cpu_type=CPUTypes.TIMING, num_cores=count, isa=ISA.RISCV, clk_freq=freq),
        memory=SingleChannelDDR3_1600(size="256MiB"),
        cache_hierarchy=CoherenceHierarchy(p["noc_topology"], p["link_cycles"]))
    board.cache_line_size = 64
    layout_flag = "0" if p["line_layout"] == "shared" else "1"
    guest = BinaryResource(local_path=str(elf), architecture=ISA.RISCV)
    board.set_se_multi_binary_workload([guest]*count,
        arguments=[[str(i),str(count),layout_flag,str(p["coherence_rounds"])] for i in range(count)],
        stdout_files=[Path(m5.options.outdir).resolve()/f"worker-{i}.txt" for i in range(count)])
    for core in board.get_processor().get_cores():
        proc = core.get_simobject().workload[0]
        proc.cmd = ["/coherence", *list(proc.cmd)[1:]]
        proc.cwd = "/"

    def record_steps():
        while True:
            print("COHERENCE_STEP", sim.get_last_exit_event_code(), int(m5.curTick()), flush=True)
            yield False

    sim = Simulator(board=board, on_exit_event={ExitEvent.WORKEND: record_steps()})
    sim.run()
    cause, code = sim.get_last_exit_event_cause(), sim.get_last_exit_event_code()
    print(f"LAB_EXIT code={code} tick={int(m5.curTick())} cause={cause}", flush=True)
    if code or cause != "exiting with last active thread context":
        raise SystemExit(code or 1)
