#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root"
sweep_kind=CPU
sweep_prefix=run
cases=(timing minor o3)
if [[ ${1:-} == --iq-sweep ]]; then
    sweep_kind=IQ
    sweep_prefix=iq
    cases=(32 64 128)
    shift
elif [[ ${1:-} == --lq-sweep ]]; then
    sweep_kind=LQ
    sweep_prefix=lq
    cases=(16 32 64)
    shift
elif [[ ${1:-} == --rob-sweep ]]; then
    sweep_kind=ROB
    sweep_prefix=rob
    cases=(96 192 384)
    shift
elif [[ ${1:-} == --issue-sweep ]]; then
    sweep_kind=ISSUE
    sweep_prefix=issue
    cases=(4 8 16)
    shift
elif [[ ${1:-} == --commit-sweep ]]; then
    sweep_kind=COMMIT
    sweep_prefix=commit
    cases=(4 8 16)
    shift
fi
if (( $# > 1 )); then
    printf 'Usage: %s [--iq-sweep | --lq-sweep | --rob-sweep | --issue-sweep | --commit-sweep] [phase-2 ROI benchmark binary]\n' "$0" >&2
    exit 2
fi
gem5_bin="${GEM5_BIN:-$root/gem5/build/RISCV/gem5.opt}"
archived="$root/results/phase02_roi/run-20261129T143824-g8nJr0/memory_roi_bench"
if [[ ! -f "$archived" ]]; then
    archived="$root/student_lab/bin/memory_roi_bench"
fi
benchmark="${1:-$archived}"
for executable in "$gem5_bin" "$benchmark"; do
    if [[ ! -x "$executable" ]]; then
        printf 'Missing executable: %s\n' "$executable" >&2
        exit 1
    fi
done
benchmark="$(realpath -- "$benchmark")"
config="$root/configs/basic/cache_validation.py"
mkdir -p results/phase03_cpu
sweep="$(mktemp -d "$root/results/phase03_cpu/$sweep_prefix-$(date +%Y%m%dT%H%M%S)-XXXXXX")"
printf '%s sweep directory: %s\n' "$sweep_kind" "$sweep"
{
    date -Is
    git -C "$root/gem5" rev-parse HEAD
    "$gem5_bin" --build-info | sed -n '/^gem5 version /p'
    sha256sum "$benchmark" "$config"
} 2>&1 | tee "$sweep/setup.log"

for variant in "${cases[@]}"; do
    cpu="$variant"
    label="$variant"
    progress="CPU $variant"
    extra=()
    if [[ "$sweep_kind" == IQ ]]; then
        cpu=o3
        label="iq-$variant"
        progress="$label"
        if [[ "$variant" != 64 ]]; then
            extra=(--o3-iq-entries "$variant")
        fi
    elif [[ "$sweep_kind" == LQ ]]; then
        cpu=o3
        label="lq-$variant"
        progress="$label"
        extra=(--o3-iq-entries 128)
        if [[ "$variant" != 32 ]]; then
            extra+=(--o3-lq-entries "$variant")
        fi
    elif [[ "$sweep_kind" == ROB ]]; then
        cpu=o3
        label="rob-$variant"
        progress="$label"
        extra=(--o3-iq-entries 128 --o3-lq-entries 64)
        if [[ "$variant" != 192 ]]; then
            extra+=(--o3-rob-entries "$variant")
        fi
    elif [[ "$sweep_kind" == ISSUE || "$sweep_kind" == COMMIT ]]; then
        cpu=o3
        label="$sweep_prefix-$variant"
        progress="$label"
        extra=(--o3-iq-entries 128 --o3-lq-entries 64 --o3-rob-entries 384)
        if [[ "$sweep_kind" == COMMIT ]]; then
            extra+=(--o3-issue-width 8)
        fi
        if [[ "$variant" != 8 ]]; then
            extra+=("--o3-$sweep_prefix-width" "$variant")
        fi
    fi
    for pattern in sequential strided random; do
        out="$sweep/$label/$pattern"
        mkdir -p "$out"
        if ! "$gem5_bin" --outdir="$out" "$config" --isa riscv --cpu "$cpu" \
            --binary "$benchmark" --kib 64 --passes 3 --access-pattern "$pattern" \
            --l1d-size 32KiB --hybrid-prefetch --no-l2-prefetch "${extra[@]}" > "$out/run.log" 2>&1; then
            cat "$out/run.log" >&2
            exit 1
        fi
        grep -E '^roi_memory_bench |^Exiting @ tick ' "$out/run.log"
    done
    printf 'Finished 3 runs for %s\n' "$progress"
done
printf 'Finished all 9 %s simulations: %s\n' "$sweep_kind" "$sweep"
