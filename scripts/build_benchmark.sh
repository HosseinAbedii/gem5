#!/usr/bin/env bash
set -Eeuo pipefail

root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
target="${1:-riscv64}"
case "$target" in
    arm64)
        default_cc="aarch64-linux-gnu-gcc"
        bundled_cc="$root/.local/cross/root/usr/bin/aarch64-linux-gnu-gcc-13"
        ;;
    riscv64)
        default_cc="riscv64-linux-gnu-gcc"
        bundled_cc="$root/.local/cross/root/usr/bin/riscv64-linux-gnu-gcc-13"
        ;;
    *)
        echo "usage: $0 [arm64|riscv64]" >&2
        exit 2
        ;;
esac

sources=("$root/benchmarks/source/memory_bench.c")
output_name=memory_bench
source_flags=()
if [[ "$target" == riscv64 && $# == 2 && ( "$2" == --roi || "$2" == --multicore ) ]]; then
    output_name=memory_roi_bench
    if [[ "$2" == --multicore ]]; then
        output_name=phase04_multicore_bench
    fi
    sources=("$root/benchmarks/source/$output_name.c" "$root/gem5/util/m5/src/abi/riscv/m5op.S")
    source_flags=(-I"$root/gem5/include")
elif (( $# > 1 )); then
    echo "usage: $0 [arm64|riscv64], or $0 riscv64 [--roi|--multicore]" >&2
    exit 2
fi

compiler_flags=()
if [[ -n "${CC:-}" ]]; then
    cc="$CC"
elif command -v "$default_cc" >/dev/null 2>&1; then
    cc="$default_cc"
elif [[ -x "$bundled_cc" ]]; then
    cc="$bundled_cc"
    sysroot="$root/.local/cross/root"
    export LD_LIBRARY_PATH="$sysroot/usr/lib/aarch64-linux-gnu${LD_LIBRARY_PATH:+:$LD_LIBRARY_PATH}"
    compiler_flags+=(
        "--sysroot=$sysroot"
        "-B$sysroot/usr/bin/"
    )
    if [[ "$target" == riscv64 ]]; then
        compiler_flags+=("-B$sysroot/usr/riscv64-linux-gnu/lib/")
    else
        compiler_flags+=("-B$sysroot/usr/aarch64-linux-gnu/lib/")
    fi
else
    echo "compiler not found: $default_cc" >&2
    echo "Set CC to a matching static cross compiler, or install $default_cc." >&2
    exit 1
fi

output="${BENCHMARK_OUTPUT:-$root/benchmarks/binaries/$target/$output_name}"
mkdir -p "$(dirname "$output")"
"$cc" "${compiler_flags[@]}" -std=c11 -O2 -Wall -Wextra -Werror -static \
    "${source_flags[@]}" "${sources[@]}" \
    -o "$output"
printf 'Built %s\n' "$output"
