#!/usr/bin/env bash
set -Eeuo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "$BASH_SOURCE")/.." && pwd -P)"
export PATH="$ROOT_DIR/.local/root/usr/bin:$ROOT_DIR/.venv/bin:$PATH"
cd "$ROOT_DIR"

passed=0
failed=0
optional_missing=0

printf 'gem5 environment check\n'
printf 'Timestamp: %s\n' "$(date --iso-8601=seconds)"
printf 'Project root: %s\n' "$ROOT_DIR"
printf '\nPlatform\n'
. /etc/os-release
printf 'OS: %s\n' "$PRETTY_NAME"
printf 'Kernel: %s\n' "$(uname -sr)"
printf 'Architecture: %s\n' "$(uname -m)"
printf 'Logical CPUs: %s\n' "$(nproc)"
printf 'Memory and swap:\n'
free -h

check_required_command() {
    local name="$1"
    if command -v "$name" >/dev/null 2>&1; then
        printf 'PASS required command %-15s %s\n' "$name" "$(command -v "$name")"
        passed=$((passed + 1))
    else
        printf 'FAIL required command %-15s not found on PATH\n' "$name"
        failed=$((failed + 1))
    fi
}

check_optional_command() {
    local name="$1"
    local label="$2"
    if command -v "$name" >/dev/null 2>&1; then
        printf 'PASS optional command %-15s %s\n' "$label" "$(command -v "$name")"
    else
        printf 'INFO optional command %-15s not found\n' "$label"
        optional_missing=$((optional_missing + 1))
    fi
}

check_required_file() {
    local label="$1"
    local path="$2"
    if [[ -f "$path" ]]; then
        printf 'PASS required file    %-15s %s\n' "$label" "$path"
        passed=$((passed + 1))
    else
        printf 'FAIL required file    %-15s missing at %s\n' "$label" "$path"
        failed=$((failed + 1))
    fi
}

printf '\nRequired build tools\n'
check_required_command python3
check_required_command python3-config
check_required_command g++
check_required_command scons
check_required_command m4
check_required_command make
check_required_command git

if command -v python3 >/dev/null 2>&1; then
    python_include="$(python3 -c 'import sysconfig; print(sysconfig.get_path("include"))')"
    check_required_file Python.h "$python_include/Python.h"
fi
check_required_file zlib.h /usr/include/zlib.h

printf '\nObserved versions\n'
printf 'Python: '
python3 --version
printf 'Python headers: '
python3-config --includes
printf 'C++ compiler: '
g++ --version | sed -n '1p'
printf 'SCons:\n'
scons --version | sed -n '1,3p'
printf 'GNU m4: '
m4 --version | sed -n '1p'
printf 'GNU Make: '
make --version | sed -n '1p'
printf 'Git: '
git --version
printf 'zlib development package: '
dpkg-query -W -f='${Version} (${Architecture})\n' zlib1g-dev

printf '\nOptional build support\n'
check_optional_command protoc protoc
if command -v protoc >/dev/null 2>&1; then
    printf 'Protocol Buffers compiler: %s\n' "$(protoc --version)"
else
    printf 'gem5 can build without protoc; protobuf trace support will be unavailable.\n'
fi

if git -C "$ROOT_DIR/gem5" rev-parse --short HEAD >/dev/null 2>&1; then
    printf '\ngem5 source revision: %s\n' "$(git -C "$ROOT_DIR/gem5" rev-parse --short HEAD)"
fi
if [[ -x "$ROOT_DIR/gem5/build/RISCV/gem5.opt" ]]; then
    printf 'RISCV optimized binary: present\n'
else
    printf 'RISCV optimized binary: not present\n'
fi

printf '\nSummary: %d required checks passed, %d required checks failed, %d optional tools unavailable.\n' "$passed" "$failed" "$optional_missing"
if (( failed > 0 )); then
    exit 1
fi
