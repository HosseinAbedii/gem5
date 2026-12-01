#!/usr/bin/env bash
set -Eeuo pipefail
root="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$root/gem5"
export PATH="$root/.local/root/usr/bin:$root/.venv/bin:$PATH"
target="${GEM5_TARGET:-RISCV}"
jobs="${GEM5_JOBS:-2}"
command -v scons >/dev/null || { echo "SCons missing: install into .venv"; exit 1; }
command -v m4 >/dev/null || { echo "m4 missing"; exit 1; }
mkdir -p "$root/logs"
{
 date -Is
 echo "Target: $target, jobs: $jobs"
 scons "build/$target/gem5.opt" -j "$jobs"
 date -Is
} 2>&1 | tee -a "$root/logs/gem5_build.log"
