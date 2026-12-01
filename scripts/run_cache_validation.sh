#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="${1:-RISCV}"
l1d_size="${2:-32KiB}"
case "$target" in
    RISCV)
        isa="riscv"
        benchmark_target="riscv64"
        ;;
    ARM)
        isa="arm"
        benchmark_target="arm64"
        ;;
    *)
        echo "usage: $0 [RISCV|ARM] [16KiB|32KiB]" >&2
        exit 2
        ;;
esac
case "$l1d_size" in
    16KiB|32KiB)
        ;;
    *)
        echo "L1D size must be 16KiB or 32KiB" >&2
        echo "usage: $0 [RISCV|ARM] [16KiB|32KiB]" >&2
        exit 2
        ;;
esac

gem5_bin="${GEM5_BIN:-$root/gem5/build/$target/gem5.opt}"
binary="${BENCHMARK_BINARY:-$root/benchmarks/binaries/$benchmark_target/memory_bench}"
if [[ ! -x "$gem5_bin" ]]; then
    echo "gem5 executable not found or not executable: $gem5_bin" >&2
    exit 1
fi
if [[ ! -f "$binary" ]]; then
    echo "Benchmark not found: $binary" >&2
    echo "Build it with scripts/build_benchmark.sh $benchmark_target" >&2
    exit 1
fi

mkdir -p "$root/results"
run_label="${l1d_size%KiB}"
out_dir="$(mktemp -d "$root/results/cache-validation-$target-l1d${run_label}-XXXXXX")"
printf 'Output directory: %s\n' "$out_dir"
"$gem5_bin" --outdir="$out_dir" \
    "$root/configs/basic/cache_validation.py" \
    --isa "$isa" --binary "$binary" \
    --mib "${WORKING_SET_MIB:-2}" --passes "${WORKING_SET_PASSES:-3}" \
    --l1d-size "$l1d_size" 2>&1 | tee "$out_dir/run.log"
