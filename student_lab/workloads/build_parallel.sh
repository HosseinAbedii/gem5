#!/usr/bin/env bash
# Maintainer command. Students use the static ELF included in the kit.
set -euo pipefail
here=$(cd "$(dirname "$0")" && pwd)
cc=${CC:-riscv64-linux-gnu-gcc}
"$cc" "$@" -std=c11 -O2 -Wall -Wextra -Werror -static -pthread \
    "$here/parallel.c" -o "$here/../bin/parallel_bench"

