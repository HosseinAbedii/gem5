#!/usr/bin/env python3
"""Rerun the three Minor cases with commit tracing and count empty ROI cycles."""
import argparse
import configparser
import gzip
import json
import os
import re
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import mkdtemp

TRACE_TICK = re.compile(r"^\s*(\d+): board\.processor\.cores\.core:")
CORE = "board.processor.cores.core"
ROOT = Path(__file__).resolve().parents[1]


def roi_stats(run):
    first, _, _ = (run / "stats.txt").read_text().partition(
        "End Simulation Statistics"
    )
    stats = dict(line.split()[:2] for line in first.splitlines()
                 if line.strip() and not line.startswith("-"))
    keys = ("simTicks", "finalTick", "simInsts", "simOps", CORE + ".numCycles")
    return tuple(int(stats[key]) for key in keys)


def trace_case(sweep, output, pattern, gem5):
    primary = sweep / "minor" / pattern
    cfg = configparser.ConfigParser(interpolation=None)
    if not cfg.read(primary / "config.ini"):
        raise FileNotFoundError(primary / "config.ini")
    core = cfg[CORE]
    if core["executeSetTraceTimeOnCommit"] != "true":
        raise RuntimeError("Minor execution trace must timestamp instructions at commit")
    benchmark = cfg[CORE + ".workload"]["executable"]
    clock = int(cfg["board.clk_domain"]["clock"])
    ticks, end, insts, ops, cycles = roi_stats(primary)
    start = end - ticks
    if ticks != cycles * clock or insts != ops:
        raise RuntimeError("Unexpected ROI cycle length or micro-op count")

    out = output / pattern
    out.mkdir()
    logfile = out / "run.log"
    with logfile.open("w") as log:
        result = subprocess.run(
            [str(gem5), "--outdir=" + str(out),
             "--debug-flags=ExecEnable,ExecUser,ExecKernel,ExecMicro",
             "--debug-start=" + str(max(0, start - 10 * clock)),
             "--debug-end=" + str(end + 10 * clock),
             "--debug-file=commit.trace.gz",
             "configs/basic/cache_validation.py", "--isa", "riscv",
             "--cpu", "minor", "--binary", benchmark, "--kib", "64",
             "--passes", "3", "--access-pattern", pattern, "--l1d-size", "32KiB",
             "--hybrid-prefetch", "--no-l2-prefetch"],
            cwd=ROOT, stdout=log, stderr=subprocess.STDOUT
        )
    if result.returncode:
        raise RuntimeError(f"Diagnostic run failed: {logfile}")
    if roi_stats(out) != roi_stats(primary):
        raise RuntimeError(f"Trace perturbed ROI timing: {logfile}")

    commits = Counter()
    with gzip.open(out / "commit.trace.gz", "rt") as trace:
        for line in trace:
            match = TRACE_TICK.match(line)
            if not match:
                continue
            tick = int(match[1])
            if start <= tick < end:
                if (tick - start) % clock:
                    raise RuntimeError(f"Commit is not on the CPU clock: {tick}")
                commits[tick] += 1
    if sum(commits.values()) != insts or max(commits.values()) > int(core["executeCommitLimit"]):
        raise RuntimeError(f"Trace does not match committed instructions: {out}")
    return {"start_tick": start, "end_tick": end, "instructions": insts,
            "cycles": cycles, "cycles_with_commit": len(commits),
            "cycles_without_commit": cycles - len(commits)}


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sweep", type=Path, help="result directory of the phase 3 CPU sweep")
    sweep = parser.parse_args().sweep.resolve()
    gem5 = Path(os.environ.get("GEM5_BIN", ROOT / "gem5/build/RISCV/gem5.opt")).resolve()
    parent = sweep / "diagnostics"
    parent.mkdir(exist_ok=True)
    output = Path(mkdtemp(prefix="minor-commit-", dir=parent))
    data = {}
    for pattern in ("sequential", "strided", "random"):
        data[pattern] = trace_case(sweep, output, pattern, gem5)
        print(pattern, data[pattern], flush=True)
    (output / "commit_summary.json").write_text(json.dumps(data, indent=2) + "\n")
    print(f"Commit diagnostics: {output}")


if __name__ == "__main__":
    main()
