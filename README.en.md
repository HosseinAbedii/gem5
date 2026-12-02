# Computer Architecture Lab with gem5

The classroom is an offline, bilingual browser interface for 26 reproducible RISC-V experiments. Students can change a form or JSON, run the connected gem5, compare cases and download an illustrated PDF, SVG charts, CSV measurements and raw simulator files. The workbench covers CPUs and pipelines, caches, DRAM, multicore execution, Ruby cache coherence, Garnet network traffic, energy and area. [Student handbook](student_lab/README.en.md) · [فارسی](README.md)

## Downloads

| Platform | You already have gem5 | Full setup |
|---|---|---|
| Windows with WSL2 | [Windows Connect](https://github.com/HosseinAbedii/gem5/releases/latest/download/Gem5-Lab-Connect.exe) | [Windows Setup](https://github.com/HosseinAbedii/gem5/releases/latest/download/Gem5-Lab-Setup.exe) |
| Ubuntu or WSL2 shell | [Linux Connect](https://github.com/HosseinAbedii/gem5/releases/latest/download/Gem5-Lab-Connect.run) | [Linux Setup](https://github.com/HosseinAbedii/gem5/releases/latest/download/Gem5-Lab-Linux.run) |

The Connect launcher searches for an existing RISC-V or ALL build. The Windows wizard uses WSL2, and the Linux launcher accepts `--gem5 /path/to/gem5.opt --lang en`. You can also use the student ZIP with Python 3.10+ and an existing engine. The release includes standard-library examples and checksums. [Latest release](https://github.com/HosseinAbedii/gem5/releases/latest)

## Run from the repository

```bash
python3 student_lab/lab.py doctor --gem5 /path/to/gem5.opt
python3 student_lab/lab.py serve --lang en --gem5 /path/to/gem5.opt
```

Open the printed loopback address. Select a lesson, edit a setting, add a comparison axis and start the run. The results page can compare two cases in the current run or use a saved run of the same lesson as its baseline. You can export the selected comparison or the full run. Language selection applies to existing results, new runs and reports.

The upstream gem5 submodule is pinned to revision `fed0e07e930f` (v26.0.0.0). To build the reference engine from source on Ubuntu, initialize the submodule and use the course build scripts.

```bash
git submodule update --init --depth 1 gem5
bash scripts/check_environment.sh
GEM5_JOBS=2 bash scripts/build_gem5.sh
bash scripts/run_hello.sh RISCV
```

## Course materials

| Material | Location |
|---|---|
| Runnable classroom and English student guide | [Student lab](student_lab/README.en.md) |
| Standalone gem5 standard-library configurations | [Examples](configs/basic) |
| Guest programs in C | [Benchmarks](benchmarks/source) |
| Historical measurements for the five course phases | [Archived results](https://github.com/HosseinAbedii/gem5/releases/download/v0.1.0/gem5-experiment-results.tar.gz) |
| Original Persian installation, validation and research reports | [Course document index](README.md#نتایج-پنج-فاز-آزمایشگاه) |

Development outputs and student histories stay local. The release builder takes an existing Git tag, snapshots the course and pinned upstream sources, creates both launcher profiles and verifies SHA-256 checksums. It builds the Windows executables with the Windows .NET Framework compiler. [Release builder](scripts/build_release.py)
