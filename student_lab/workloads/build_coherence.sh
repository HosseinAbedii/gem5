#!/usr/bin/env bash
# Build the small libc-free RV64 coherence guest.
set -euo pipefail

here=$(cd "$(dirname "$0")" && pwd)
repo_root=$(cd "$here/../.." && pwd)

if command -v riscv64-linux-gnu-gcc >/dev/null 2>&1; then
    cc=$(command -v riscv64-linux-gnu-gcc)
elif [[ -x "$repo_root/.local/cross/root/usr/bin/riscv64-linux-gnu-gcc-13" ]]; then
    # Use the repository's already cached cross compiler; no install required.
    cc="$repo_root/.local/cross/root/usr/bin/riscv64-linux-gnu-gcc-13"
else
    echo "RISC-V cross GCC not found; put riscv64-linux-gnu-gcc on PATH." >&2
    exit 1
fi

# The cached cross binutils are relocatable and use their bundled shared libs.
cross_lib="$repo_root/.local/cross/root/usr/lib/aarch64-linux-gnu"
if [[ -d "$cross_lib" ]]; then
    export LD_LIBRARY_PATH="$cross_lib"
fi

if [[ "$#" -ge 1 ]]; then
    output=$1
else
    output="$here/../bin/coherence.riscv"
fi
mkdir -p "$(dirname "$output")"

"$cc" \
    -march=rv64imac -mabi=lp64 \
    -nostdlib -nostartfiles -nodefaultlibs -static -no-pie \
    -Wl,-e,_start -Wl,--build-id=none -Wl,--no-relax -Wl,-s \
    "$here/coherence.S" -o "$output"
