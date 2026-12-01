#!/usr/bin/env bash
set -uo pipefail

ROOT_DIR="$(cd -- "$(dirname -- "$BASH_SOURCE")/.." && pwd -P)"
GEM5_DIR="$ROOT_DIR/gem5"
GEM5_BIN="${GEM5_BIN:-$GEM5_DIR/build/RISCV/gem5.opt}"
RESULTS_ROOT="$ROOT_DIR/results"
PINNED_REVISION="fed0e07e930fecf1e73dce94dd44e69a5bf70c46"
CHECKS_PASSED=0
CHECKS_FAILED=0

pass() {
    printf 'PASS %s\n' "$*"
    CHECKS_PASSED=$((CHECKS_PASSED + 1))
}

fail() {
    printf 'FAIL %s\n' "$*"
    CHECKS_FAILED=$((CHECKS_FAILED + 1))
}

latest_result_dir() {
    local name_pattern="$1"
    if [[ -d "$RESULTS_ROOT" ]]; then
        find "$RESULTS_ROOT" -mindepth 1 -maxdepth 1 -type d \
            -name "$name_pattern" -printf '%T@ %p\n' 2>/dev/null |
            sort -nr |
            sed -n '1s/^[^ ]* //p'
    fi
}

resolve_result_dir() {
    local override="$1"
    local name_pattern="$2"
    if [[ -n "$override" ]]; then
        if [[ "$override" == /* ]]; then
            printf '%s' "$override"
        else
            printf '%s/%s' "$ROOT_DIR" "$override"
        fi
    else
        latest_result_dir "$name_pattern"
    fi
}

require_nonempty_file() {
    local label="$1"
    local path="$2"
    if [[ -s "$path" ]]; then
        pass "$label: non-empty file $path"
    else
        fail "$label: required file missing or empty: $path"
    fi
}

require_directory() {
    local label="$1"
    local path="$2"
    if [[ -d "$path" ]]; then
        pass "$label: result directory exists: $path"
    else
        fail "$label: required result directory missing: $path"
    fi
}

require_marker() {
    local label="$1"
    local path="$2"
    local marker="$3"
    if [[ -s "$path" ]] && grep -Fq -- "$marker" "$path"; then
        pass "$label: success marker found in $path"
    else
        fail "$label: success marker '$marker' not found in $path"
    fi
}

require_case_insensitive_marker() {
    local label="$1"
    local path="$2"
    local marker="$3"
    if [[ -s "$path" ]] && grep -Fiq -- "$marker" "$path"; then
        pass "$label: success marker found in $path"
    else
        fail "$label: success marker '$marker' not found in $path"
    fi
}

require_regex_marker() {
    local label="$1"
    local path="$2"
    local pattern="$3"
    if [[ -s "$path" ]] && grep -Eq -- "$pattern" "$path"; then
        pass "$label: workload output marker found in $path"
    else
        fail "$label: expected workload output pattern '$pattern' not found in $path"
    fi
}

require_positive_instruction_stat() {
    local label="$1"
    local path="$2"
    if [[ -s "$path" ]] && grep -Eq '(^|[.])simInsts[[:space:]]+[1-9][0-9]*([[:space:]#]|$)' "$path"; then
        pass "$label: positive simInsts counter found in $path"
    else
        fail "$label: positive simInsts counter not found in $path"
    fi
}

require_normal_exit() {
    local label="$1"
    local path="$2"
    local pattern='Exiting @ tick[[:space:]]+[0-9]+ because (exiting with last active thread context|workload called exit|m5_exit instruction encountered)'
    if [[ -s "$path" ]] && grep -Eiq -- "$pattern" "$path"; then
        pass "$label: normal gem5 exit marker found in $path"
    else
        fail "$label: normal gem5 exit marker not found in $path"
    fi
}

validate_result() {
    local label="$1"
    local output_dir="$2"
    local success_marker="$3"
    local marker_kind="$4"
    local stats_file="$output_dir/stats.txt"
    local config_file="$output_dir/config.ini"
    local run_log_file="$output_dir/run.log"

    printf '\n%s results\n' "$label"
    require_directory "$label" "$output_dir"
    require_nonempty_file "$label stats" "$stats_file"
    require_nonempty_file "$label config" "$config_file"
    require_nonempty_file "$label run log" "$run_log_file"
    require_marker "$label simulation statistics" "$stats_file" 'Begin Simulation Statistics'
    require_positive_instruction_stat "$label simulation statistics" "$stats_file"
    if [[ "$marker_kind" == regex ]]; then
        require_regex_marker "$label" "$run_log_file" "$success_marker"
    elif [[ "$marker_kind" == icase ]]; then
        require_case_insensitive_marker "$label" "$run_log_file" "$success_marker"
    else
        require_marker "$label" "$run_log_file" "$success_marker"
    fi
    require_normal_exit "$label" "$run_log_file"
}

printf 'gem5 installation validation\n'
printf 'Timestamp: %s\n' "$(date --iso-8601=seconds)"
printf 'Project root: %s\n' "$ROOT_DIR"
printf 'Pinned source revision: %s\n' "$PINNED_REVISION"

printf '\nSource revision\n'
source_log="$ROOT_DIR/logs/source_download.log"
if [[ -s "$source_log" ]] && grep -Fq "switching to '$PINNED_REVISION'" "$source_log"; then
    pass "source download log records pinned revision $PINNED_REVISION"
else
    fail "source download log does not record pinned revision $PINNED_REVISION: $source_log"
fi
actual_revision="$(git -C "$GEM5_DIR" rev-parse HEAD 2>/dev/null || true)"
if [[ "$actual_revision" == "$PINNED_REVISION" ]]; then
    pass "gem5 checkout HEAD matches pinned revision $actual_revision"
else
    fail "gem5 checkout revision is '$actual_revision'; expected $PINNED_REVISION"
fi

printf '\nSimulator executable\n'
if [[ -x "$GEM5_BIN" ]]; then
    pass "gem5 executable is present: $GEM5_BIN"
    if build_info_output="$("$GEM5_BIN" --build-info 2>&1)"; then
        build_version="$(grep -im1 '^gem5 version ' <<< "$build_info_output" || true)"
        if [[ -n "$build_version" ]]; then
            pass "gem5 --build-info succeeded: $build_version"
        else
            fail "gem5 --build-info did not report a gem5 version"
        fi
    else
        fail "gem5 --build-info failed: $build_info_output"
    fi
    if help_output="$("$GEM5_BIN" --help 2>&1)"; then
        if [[ -n "$help_output" ]]; then
            pass "gem5 --help succeeded and returned usage text"
        else
            fail "gem5 --help returned no output"
        fi
    else
        fail "gem5 --help failed: $help_output"
    fi
else
    fail "required gem5 executable missing or not executable: $GEM5_BIN"
    printf 'SKIP gem5 --build-info and --help: executable unavailable\n'
fi

printf '\nWorkload inputs\n'
if [[ -x "$ROOT_DIR/benchmarks/binaries/riscv-hello" ]]; then
    pass "hello workload executable is present: $ROOT_DIR/benchmarks/binaries/riscv-hello"
else
    fail "hello workload executable missing or not executable: $ROOT_DIR/benchmarks/binaries/riscv-hello"
fi
if [[ -x "$ROOT_DIR/benchmarks/binaries/riscv64/memory_bench" ]]; then
    pass "memory workload executable is present: $ROOT_DIR/benchmarks/binaries/riscv64/memory_bench"
else
    fail "memory workload executable missing or not executable: $ROOT_DIR/benchmarks/binaries/riscv64/memory_bench"
fi

HELLO_RESULT_DIR="$(resolve_result_dir "${HELLO_RESULT_DIR:-}" 'hello-RISCV*')"
MEMORY_RESULT_DIR="$(resolve_result_dir "${MEMORY_RESULT_DIR:-}" 'cache-validation-RISCV*')"
printf '\nSelected result directories\n'
if [[ -n "$HELLO_RESULT_DIR" ]]; then
    printf 'hello: %s\n' "$HELLO_RESULT_DIR"
    validate_result "hello" "$HELLO_RESULT_DIR" 'Hello World' icase
else
    printf 'hello: no matching result directory found\n'
    fail "hello: no results directory matches results/hello-RISCV*; set HELLO_RESULT_DIR to select one"
fi
if [[ -n "$MEMORY_RESULT_DIR" ]]; then
    printf 'memory: %s\n' "$MEMORY_RESULT_DIR"
    validate_result "memory" "$MEMORY_RESULT_DIR" 'memory_bench mib=[1-9][0-9]* passes=[1-9][0-9]* checksum=[0-9]+ elapsed_ns=[0-9]+' regex
else
    printf 'memory: no matching result directory found\n'
    fail "memory: no results directory matches results/cache-validation-RISCV*; set MEMORY_RESULT_DIR to select one"
fi

printf '\nSummary: %d checks passed, %d checks failed.\n' "$CHECKS_PASSED" "$CHECKS_FAILED"
if (( CHECKS_FAILED > 0 )); then
    exit 1
fi
exit 0
