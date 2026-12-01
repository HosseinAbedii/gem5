#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
gem5_bin="${GEM5_BIN:-$root/gem5/build/RISCV/gem5.opt}"
if [[ ! -x "$gem5_bin" ]]; then
    printf 'Missing RISC-V gem5 executable: %s\n' "$gem5_bin" >&2
    exit 1
fi
mkdir -p results/phase02_roi
sweep_dir="$(mktemp -d "$root/results/phase02_roi/run-$(date +%Y%m%dT%H%M%S)-XXXXXX")"
printf 'ROI sweep directory: %s\n' "$sweep_dir"
binary="$sweep_dir/memory_roi_bench"
config="$root/configs/basic/cache_validation.py"
{
    date -Is
    git -C "$root/gem5" rev-parse HEAD
    "$gem5_bin" --build-info | sed -n '/^gem5 version /p'
    BENCHMARK_OUTPUT="$binary" "$root/scripts/build_benchmark.sh" riscv64 --roi
    sha256sum "$binary" "$config" "$root/benchmarks/source/memory_roi_bench.c" \
        "$root/gem5/util/m5/src/abi/riscv/m5op.S"
} 2>&1 | tee "$sweep_dir/setup.log"

for pattern in sequential strided random; do
    for data_kib in 8 24 64; do
        for l1d_kib in 16 32; do
            for mode in off full no-l2; do
                case "$mode" in
                    off) prefetch=(--no-prefetch) ;;
                    full) prefetch=(--hybrid-prefetch) ;;
                    no-l2) prefetch=(--hybrid-prefetch --no-l2-prefetch) ;;
                esac
                out="$sweep_dir/$pattern/data-${data_kib}KiB-l1d-${l1d_kib}KiB/$mode"
                mkdir -p "$out"
                if ! "$gem5_bin" --outdir="$out" "$config" --isa riscv --binary "$binary" \
                    --kib "$data_kib" --passes 3 --access-pattern "$pattern" \
                    --l1d-size "${l1d_kib}KiB" "${prefetch[@]}" > "$out/run.log" 2>&1; then
                    cat "$out/run.log" >&2
                    exit 1
                fi
            done
        done
    done
    printf 'Finished 18 ROI runs for %s\n' "$pattern"
done
printf 'Finished all 54 simulations: %s\n' "$sweep_dir"
