#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="${1:-RISCV}"
case "$target" in
    RISCV)
        isa="riscv"
        ;;
    ARM)
        isa="arm"
        ;;
    *)
        echo "usage: $0 [RISCV|ARM]" >&2
        exit 2
        ;;
esac

gem5_bin="${GEM5_BIN:-$root/gem5/build/$target/gem5.opt}"
if [[ ! -x "$gem5_bin" ]]; then
    echo "gem5 executable not found or not executable: $gem5_bin" >&2
    exit 1
fi

args=(--isa "$isa")
if [[ -n "${WORKLOAD_BINARY:-}" ]]; then
    args+=(--binary "$WORKLOAD_BINARY")
elif [[ "$isa" == arm ]]; then
    binary="$root/benchmarks/binaries/arm64-hello"
    if [[ ! -f "$binary" ]]; then
        echo "Set WORKLOAD_BINARY to a static ARM64 hello binary." >&2
        exit 1
    fi
    args+=(--binary "$binary")
fi

mkdir -p "$root/results"
out_dir="$(mktemp -d "$root/results/hello-$target-XXXXXX")"
printf 'Output directory: %s\n' "$out_dir"
"$gem5_bin" --outdir="$out_dir" \
    "$root/configs/basic/hello.py" "${args[@]}" 2>&1 | tee "$out_dir/run.log"
