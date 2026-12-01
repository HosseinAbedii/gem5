# Guest programs

Students run the statically linked RISC-V executables in `bin/`. The source and rebuild instructions below are for course maintainers. The release includes the m5 instruction header and assembly needed to build the ROI workload with a RISC-V GNU/Linux toolchain.

```bash
cd workloads
riscv64-linux-gnu-gcc -std=c11 -O2 -Wall -Wextra -Werror -static -Iinclude memory_roi_bench.c m5op.S -o ../bin/memory_roi_bench
bash build_parallel.sh
```

The timing and pipeline lessons use the archived Phase 2 ROI executable. The portable parallel reduction uses POSIX threads or independent processes to divide a fixed number of additions. The hello program in the kit is the RISC-V sample from the upstream gem5 test programs. The gem5 source and license notices accompany the release.

In the source workspace, the original memory benchmark is under `benchmarks/source/` and the m5 headers are under `gem5/include/`. The release packager brings those sources together in this folder.

