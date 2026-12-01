#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
gem5_bin="${GEM5_BIN:-$root/gem5/build/RISCV/gem5.opt}"
config="$root/configs/basic/phase04_multicore.py"
if [[ ! -x "$gem5_bin" ]]; then
    printf 'Missing RISC-V gem5 executable: %s\n' "$gem5_bin" >&2
    exit 1
fi

mkdir -p results/phase04_multicore
sweep="$(mktemp -d "$root/results/phase04_multicore/run-$(date +%Y%m%dT%H%M%S)-XXXXXX")"
binary="$sweep/phase04_multicore_bench"
printf 'Phase 4 sweep directory: %s\n' "$sweep"
{
    date -Is
    git -C "$root/gem5" rev-parse HEAD
    "$gem5_bin" --build-info | sed -n '/^gem5 version /p'
    BENCHMARK_OUTPUT="$binary" "$root/scripts/build_benchmark.sh" riscv64 --multicore
    sha256sum "$binary" "$config" "$root/benchmarks/source/phase04_multicore_bench.c" \
        "$root/gem5/util/m5/src/abi/riscv/m5op.S" "$root/scripts/build_benchmark.sh" \
        "$root/scripts/run_phase04_multicore.sh"
} 2>&1 | tee "$sweep/setup.log"

failed_verifications=0

run_case() {
    local group="$1" cores="$2" pattern="$3" size="$4"
    local out="$sweep/$group/cores-$cores/$pattern"
    mkdir -p "$out"
    if ! "$gem5_bin" --outdir="$out" "$config" --binary "$binary" \
        --cores "$cores" --pattern "$pattern" --passes 3 --l2-size "$size" \
        --release-file "$out/release.flag" > "$out/run.log" 2>&1; then
        cat "$out/run.log" >&2
        return 1
    fi
    if ! python3 scripts/verify_phase04_run.py --outdir "$out" --cores "$cores" --pattern "$pattern"; then
        printf 'Verification failed for %s\n' "$out" >&2
        failed_verifications=$((failed_verifications + 1))
    fi
}

for cores in 1 2 4; do
    for pattern in sequential strided random; do
        run_case baseline "$cores" "$pattern" 256KiB
    done
done
for pattern in sequential strided random; do
    run_case l2-32k 4 "$pattern" 32KiB
done

if (( failed_verifications > 0 )); then
    printf '%d cases require verification in %s\n' "$failed_verifications" "$sweep" >&2
    exit 1
fi
python3 scripts/analyze_phase04.py "$sweep"
printf 'Finished 12 Phase 4 simulations: %s\n' "$sweep"
