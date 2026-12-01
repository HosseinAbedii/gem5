#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
gem5_bin="${GEM5_BIN:-$root/gem5/build/RISCV/gem5.opt}"
prefetch=on
prefetch_args=()
case "$#:${1:-}:${2:-}:${3:-}:${4:-}" in
    0::::) ;;
    1:--no-prefetch:::)
        prefetch=off
        prefetch_args=(--no-prefetch)
        ;;
    1:--hybrid-prefetch:::)
        prefetch=hybrid
        prefetch_args=(--hybrid-prefetch)
        ;;
    2:--hybrid-prefetch:--no-l1i-prefetch::)
        prefetch=hybrid-no-l1i
        prefetch_args=(--hybrid-prefetch --no-l1i-prefetch)
        ;;
    2:--hybrid-prefetch:--no-l1d-prefetch::)
        prefetch=hybrid-no-l1d
        prefetch_args=(--hybrid-prefetch --no-l1d-prefetch)
        ;;
    2:--hybrid-prefetch:--no-l2-prefetch::)
        prefetch=hybrid-no-l2
        prefetch_args=(--hybrid-prefetch --no-l2-prefetch)
        ;;
    2:--prefetch-only:L1I::|2:--prefetch-only:L1D::|2:--prefetch-only:L2::)
        prefetch="only-${2,,}"
        prefetch_args=(--prefetch-only "$2")
        ;;
    3:--prefetch-only:L1I:--l1i-on-inst:)
        prefetch=only-l1i-on-inst
        prefetch_args=(--prefetch-only L1I --l1i-on-inst)
        ;;
    4:--prefetch-only:L1I:--l1i-on-inst:--l1i-next-line)
        prefetch=only-l1i-next-line
        prefetch_args=(--prefetch-only L1I --l1i-on-inst --l1i-next-line)
        ;;
    *)
        printf 'Usage: %s [--no-prefetch | --hybrid-prefetch [--no-l1i-prefetch | --no-l1d-prefetch | --no-l2-prefetch] | --prefetch-only LEVEL [--l1i-on-inst [--l1i-next-line]]]\n' "$0" >&2
        printf 'LEVEL is L1I, L1D, or L2. The --l1i-* flags require L1I.\n' >&2
        exit 2
        ;;
esac
if [[ ! -x "$gem5_bin" ]]; then
    printf 'Missing RISC-V gem5 executable: %s\n' "$gem5_bin" >&2
    exit 1
fi
if [[ -n ${BENCHMARK_BINARY:-} && ! -x $BENCHMARK_BINARY ]]; then
    printf 'Missing benchmark executable: %s\n' "$BENCHMARK_BINARY" >&2
    exit 1
fi
mkdir -p "$root/results/phase02_l1d"
sweep_dir="$(mktemp -d "$root/results/phase02_l1d/run-prefetch-$prefetch-$(date +%Y%m%dT%H%M%S)-XXXXXX")"
printf 'Sweep output directory: %s\n' "$sweep_dir"
config="$root/configs/basic/cache_validation.py"
if [[ -n ${BENCHMARK_BINARY:-} ]]; then
    binary="$(realpath -- "$BENCHMARK_BINARY")"
else
    binary="$sweep_dir/memory_bench"
fi
{
    date -Is
    printf 'Cache prefetch: %s\n' "$prefetch"
    git -C "$root/gem5" rev-parse HEAD
    "$gem5_bin" --build-info | sed -n '/^gem5 version /p'
    if [[ -z ${BENCHMARK_BINARY:-} ]]; then
        BENCHMARK_OUTPUT="$binary" "$root/scripts/build_benchmark.sh" riscv64
        sha256sum "$root/benchmarks/source/memory_bench.c"
    fi
    sha256sum "$binary" "$config"
} 2>&1 | tee "$sweep_dir/setup.log"

for data_kib in 8 24 64; do
    for l1d_kib in 16 32; do
        out_dir="$sweep_dir/data-${data_kib}KiB-l1d-${l1d_kib}KiB"
        mkdir "$out_dir"
        "$gem5_bin" --outdir="$out_dir" "$config" \
            --isa riscv --binary "$binary" --kib "$data_kib" --passes 3 \
            --l1d-size "${l1d_kib}KiB" "${prefetch_args[@]}" 2>&1 | tee "$out_dir/run.log"
    done
done
printf 'Finished all six simulations: %s\n' "$sweep_dir"
