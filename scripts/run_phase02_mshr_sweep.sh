#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"

cpu="${1:-timing}"
if [[ "$cpu" != timing && "$cpu" != o3 ]]; then
    printf 'Usage: %s [timing|o3]\n' "$0" >&2
    exit 2
fi

gem5_bin="${GEM5_BIN:-$root/gem5/build/RISCV/gem5.opt}"
archived="$root/results/phase02_roi/run-20261129T143824-g8nJr0/memory_roi_bench"
if [[ ! -f "$archived" ]]; then
    archived="$root/student_lab/bin/memory_roi_bench"
fi
binary="${BENCHMARK_BINARY:-$archived}"
config="$root/configs/basic/phase02_mshr_validation.py"
if [[ ! -x "$gem5_bin" ]]; then
    printf 'Missing RISC-V gem5 executable: %s\n' "$gem5_bin" >&2
    exit 1
fi
if [[ ! -f "$binary" ]]; then
    printf 'Missing archived Phase 02 benchmark: %s\n' "$binary" >&2
    exit 1
fi

result_parent="$root/results/phase02_mshr/$cpu"
mkdir -p "$result_parent"
sweep_dir="$(mktemp -d "$result_parent/run-$(date +%Y%m%dT%H%M%S)-XXXXXX")"
printf 'MSHR sweep directory: %s\n' "$sweep_dir"
{
    date -Is
    printf 'cpu=%s\n' "$cpu"
    git -C "$root/gem5" rev-parse HEAD
    "$gem5_bin" --build-info | sed -n '/^gem5 version /p'
    printf 'binary=%s\n' "$binary"
    sha256sum "$binary" "$config" "$root/scripts/run_phase02_mshr_sweep.sh" \
        "$root/configs/basic/cache_validation.py" \
        "$root/benchmarks/source/memory_roi_bench.c" \
        "$root/gem5/util/m5/src/abi/riscv/m5op.S"
} 2>&1 | tee "$sweep_dir/setup.log"

for pattern in sequential strided random; do
    for mshrs in 8 16 32; do
        out="$sweep_dir/$pattern/mshrs-$mshrs"
        mkdir -p "$out"
        if ! "$gem5_bin" --outdir="$out" "$config" \
            --binary "$binary" --pattern "$pattern" --mshrs "$mshrs" --cpu "$cpu" \
            > "$out/run.log" 2>&1; then
            cat "$out/run.log" >&2
            exit 1
        fi
    done
    printf 'Finished 3 MSHR capacities for %s / %s\n' "$cpu" "$pattern"
done
printf 'Finished all 9 %s MSHR simulations: %s\n' "$cpu" "$sweep_dir"