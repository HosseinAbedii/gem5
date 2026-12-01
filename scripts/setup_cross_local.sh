#!/usr/bin/env bash
set -euo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
mkdir -p "$root/.local/cross/pkgs" "$root/.local/cross/root"
cd "$root/.local/cross/pkgs"
apt download gcc-13-riscv64-linux-gnu cpp-13-riscv64-linux-gnu gcc-13-riscv64-linux-gnu-base binutils-riscv64-linux-gnu libgcc-13-dev-riscv64-cross libc6-dev-riscv64-cross libc6-riscv64-cross linux-libc-dev-riscv64-cross libgcc-s1-riscv64-cross libgomp1-riscv64-cross libatomic1-riscv64-cross
for deb in ./*.deb; do dpkg-deb -x "$deb" ../root; done
echo "Compiler: $root/.local/cross/root/usr/bin/riscv64-linux-gnu-gcc-13"
