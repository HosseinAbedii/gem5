# Basic gem5 SE examples

These scripts use the gem5 v26 standard library and run syscall-emulation (SE)
workloads on `SimpleBoard`.

## RISC-V hello

`hello.py` defaults to `benchmarks/binaries/riscv-hello`, the static RISC-V
hello binary from the official gem5 resources, when present. A fresh checkout
uses the RISC-V hello executable in `student_lab/bin/`. From the workspace root:

```sh
scripts/run_hello.sh RISCV
```

For ARM64, pass a local static ARM64 binary through `WORKLOAD_BINARY`:

```sh
WORKLOAD_BINARY=/path/to/arm64/hello scripts/run_hello.sh ARM
```

The gem5 build target and workload ISA must match. `GEM5_BIN` can override the
default `gem5/build/{RISCV,ARM}/gem5.opt` path.

## Memory/cache workload

The C benchmark initializes a configurable working set and reads it in full
for several passes. It prints a checksum and basic elapsed-time measurement;
gem5's `stats.txt` contains the simulated cache and memory statistics. The
config uses one timing core, a private 32 KiB L1 instruction cache, a private
16 KiB or 32 KiB L1 data cache, a shared 256 KiB L2, and single-channel
DDR3-1600. Each invocation gets a unique directory under `results/`, and
simulator output is saved there as `run.log`.

Build a static binary with the matching cross compiler, then run it:

```sh
scripts/build_benchmark.sh riscv64
scripts/run_cache_validation.sh RISCV
```

Run both L1D sizes to compare them; the default is 32 KiB:

```sh
scripts/run_cache_validation.sh RISCV 16KiB
scripts/run_cache_validation.sh RISCV 32KiB
```

For ARM64, use `scripts/build_benchmark.sh arm64` and
`scripts/run_cache_validation.sh ARM`. `CC` overrides the default cross
compiler; the selected compiler must produce a static executable for the
requested target. `WORKING_SET_MIB` and `WORKING_SET_PASSES` override the
benchmark's default 2 MiB and 3 read passes.

The scripts prepare the runnable configurations and workloads; they do not
record a successful simulation run.
