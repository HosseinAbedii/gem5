# gem5 Classroom

Choose a lesson, edit its settings, and run a real RISC-V program on your local gem5. The lab records each configuration, validates the guest output, and keeps the reports and raw measurements on your computer. You can switch between English and Persian in the header, including when you reopen an older run. [راهنمای فارسی](README.md)

## Connect your simulator

Use the **Connect** launcher with an existing RISC-V or ALL build of gem5 26 or later. Place it next to `gem5.opt`, inside the source tree, or near a folder named `gem5`. It also searches the Linux PATH and common build locations. Open the connection indicator in the lab to search again or enter a Linux path.

| Environment | Connect to an existing build | Full setup for a new machine |
|---|---|---|
| Windows 10 or 11 with WSL2 | `Gem5-Lab-Connect.exe` | `Gem5-Lab-Setup.exe` |
| Ubuntu or a WSL2 terminal | `bash Gem5-Lab-Connect.run --lang en` | `bash Gem5-Lab-Linux.run --lang en` |

On Windows, choose the WSL distribution containing gem5. The full setup can prepare WSL2 and Ubuntu 24.04 on a compatible machine. Windows may require administrator approval, a restart, and creation of a Linux user. Then reopen the launcher. On each platform the wizard verifies Hello World, L1 cache and the O3 pipeline using actual guest runs and report files. Later launches reuse the verified installation. The local browser address is also available to copy.

Pass `--gem5 /path/to/gem5/build/RISCV/gem5.opt` to choose a build. On Linux, `--no-browser` prints the address, `--check-only` checks the setup, and `--retest` repeats the three runs. With the portable ZIP, extract the entire folder and run the following commands in it.

```bash
python3 lab.py doctor --lang en
python3 lab.py serve --lang en --gem5 /path/to/gem5/build/RISCV/gem5.opt
```

The Python entry point requires Python 3.10 or later. A build path can also be supplied through `GEM5_BIN` or `GEM5_ROOT`. The Windows ZIP launcher uses the current WSL distribution or `GEM5_WSL_DISTRO`. The wizard keeps run history under `~/.local/share/gem5-classroom/runs`; a direct launch uses the lab's `runs/` directory. Use `--output` with `serve` or `run` to select another directory.

## Run a lesson

1. Choose one of the 26 lessons in the library. Each begins with an architecture question and a runnable configuration.
2. Select a processor and edit the form. Select a field to highlight its component on the diagram, or select a component to reach its settings.
3. Use **Processor cores** to select 1, 2 or 4 cores, or compare all three. From a single-core lesson, this opens the parallel processing workshop with the selected CPU. The same array reduction is divided between the simulated cores. Select **Core layout** to inspect private caches, the shared L2, and the recorded activity per core in a completed run.
4. Add a comparison axis and choose its values. With multiple axes, the lab runs every combination up to 72 cases. A value on an axis overrides the corresponding fixed value.
5. Run the experiment. **Run progress** shows the active settings, completed cases, elapsed time and timestamped events through measurement and PDF generation. Results keep the event history. Reuse an earlier run's settings to open an editable copy.

| Topic | What to vary | Measurements to inspect |
|---|---|---|
| CPU and pipeline | Five CPU families, O3 queues, reorder buffer, issue and commit width, branch predictor, Minor pipeline delays | Simulated time, IPC, CPI, queue-full events, retirement and issue distributions, mispredictions |
| Cache workshop | L1 instruction/data and L2 capacities, line size (32/64/128 B), associativity, MSHRs, write buffers and prefetching | Demand misses, L1D miss rate, lower-level requests and runtime |
| Main memory workshop | DDR3-1600, DDR3-2133 or DDR4-2400, 128–1024 MiB, 1/2/4 channels and DRAM page policy | Read bandwidth, mean read latency, row-hit rate, read/write bursts and transferred bytes |
| Parallel execution | Core count, threads, processes, shared L2 capacity and banks | Time, speedup and efficiency against a matching single-core case |
| Energy and area | L1D capacity, SRAM cell size and commit width | CACTI cache estimates, DRAMPower energy and power, estimated data-array area |

The lessons run user programs in RISC-V syscall emulation. Atomic CPU timings use an approximation. NonCachingSimpleCPU bypasses the caches. The shared-L2 contention lesson uses its fixed O3 configuration. Full-system boot and other guest ISAs require separate configurations.

**Ruby and Garnet cache coherence.** Open the lesson in the multicore group. The default experiment compares two TimingSimple cores accessing one shared cache line with the same cores accessing separate lines. Step through the measured reads, core 0’s write and subsequent rereads. Each cache card shows the line’s state after that access. MI_example gives a single core the valid copy, even on a read. Use one or four cores, change the round count, or compare the single-router and line networks and their link latency. Packets, flits and simulated time cover the whole guest, including synchronization. Invalidations count only the watched lines. Trace downloads and the illustrated PDF preserve the evidence from each case. The connected RISC-V build must include MI_example, Garnet and ProtocolTrace (such as a compatible gem5.opt). [Runnable layout and topology comparison](examples/ruby-garnet.json)

## Explore a shared L3 cache

Open **Shared L3 cache workshop** to compare L3 off, 256 KiB and 1024 KiB. The same guest scans 512 KiB three times with a 64 KiB L2. Select a case to see the physical path to DRAM, cache sets, ways and line size. You can also vary the L3 capacity, associativity, stage latency, MSHRs and replacement policy in the cache, memory, CPU and parallel workshops.

The results compare simulated time and memory-controller traffic with L3 demand accesses, hits, misses, hit rate and mean miss latency. L3 counters are blank when the level is off. Atomic mode provides a structural configuration with approximate timing. Use TimingSimple, Minor or O3 for timed cache counters. For a multicore run, select **Processor cores** to open the parallel workload and share one L3 across the cores and L2 banks.

## Build a processor profile

Select **Create or add a processor** and choose a concrete class advertised by your connected binary. The lab supports compatible RISC-V TimingSimple, Minor, O3, AtomicSimple and NonCachingSimple derivatives. Give the profile a name, choose its parameters, and optionally select up to four core-zero counters. The editor offers recent counters from the same class and accepts an exact suffix from `stats.txt`, such as `numCycles`. A parameter omitted from the profile inherits the experiment or class default.

Import `examples/o3-custom-processors.json` to compare two O3 profiles with the same workload. You can share one profile as JSON or export an experiment containing all of its processor definitions. Changing a profile creates a new identity, so a recorded run retains its original model. To experiment with a new microarchitecture, build its class into gem5 first.

## Read and compare results

Choose a reference run and case, then a case from the open result. The reference may be any completed run of the same lesson in this history. Paired bars use a shared scale for each metric. The table shows both measurements, their difference, and the change relative to the reference. Turn on all recorded counters for the complete table. For a percentage rate, an absolute change is in percentage points. A missing measurement or a relative change with a zero reference is displayed as a dash.

Speedup over the reference is its simulated time divided by the selected time. The comparison lists changed settings and checks workload identity, measurement scope and gem5 version. Vary one setting at a time to investigate its effect. Use the architecture view to locate relevant counters. The method section records how the interval was measured and includes the guest SHA-256 digest. The main memory workshop includes guest startup and initialization. Read latency and row-hit rates are weighted by read bursts across channels. A larger simulated RAM can produce the same timing when the working set already fits.

**Print or save this comparison as PDF** keeps the chosen reference, case and visible counters. The **PDF report** covers the full run with architectural illustrations, case charts, measurements and method. Inspect a parameter response, a two-axis heatmap, the relationship between two metrics, a component breakdown, or ranked cases. Available views depend on the measurements. Select a mark to inspect the recorded CPU, cache or RAM for that case. The workbench previews those same components as you edit. Save the selected chart as SVG or print it to PDF.

| File | Contents |
|---|---|
| `experiment.json` | Portable input, axes and frozen processor profiles |
| `result.json` | Per-case effective settings, raw numeric metrics, simulator version and guest digest |
| `measurements.csv` | Numeric cases and parameters, including custom counters |
| `case-*/stats.txt`, `config.ini`, `config.json`, `run.log` | Original gem5 statistics, instantiated configuration and guest output |
| ZIP | The run's reports, input, charts, measurements and original files |

## Share an assignment

The ZIP includes a JSON example for every lesson. The machine-readable keys and numeric values are the same in both languages. From the extracted lab, save a template, edit it and run it from the terminal.

```bash
python3 lab.py template ram > memory.json
python3 lab.py run --lang en memory.json
```

For example, the following experiment compares channel count while holding the program, DRAM type, memory size and page policy fixed.

```json
{
  "version": 1,
  "lesson": "ram",
  "parameters": {"dram_type": "ddr3_1600", "ram_mib": 256, "page_policy": "open_adaptive"},
  "sweep": {"mem_channels": [1, 2, 4]}
}
```
