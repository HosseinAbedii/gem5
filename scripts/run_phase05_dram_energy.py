#!/usr/bin/env python3
"""Measure DRAMPower over the same ROI as an existing Phase 3 commit sweep."""

import argparse
import configparser
import json
import math
import os
import re
import runpy
import shlex
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CONFIG = ROOT / "configs/basic/cache_validation.py"
DRAM = "board.memory.mem_ctrl.dram"
BLOCK = re.compile(
    r"(?ms)^-+ Begin Simulation Statistics -+[ \t]*\n"
    r"(.*?)^-+ End Simulation Statistics[ \t]+-+[ \t]*$"
)
ENERGIES = (
    "actEnergy", "preEnergy", "readEnergy", "writeEnergy", "refreshEnergy",
    "actBackEnergy", "preBackEnergy", "actPowerDownEnergy",
    "prePowerDownEnergy", "selfRefreshEnergy",
)


def stats_blocks(directory):
    text = (directory / "stats.txt").read_text()
    return [
        dict(line.split()[:2] for line in block.splitlines() if line.strip())
        for block in BLOCK.findall(text)
    ]


def rank_energy(roi, ranks):
    seconds = int(roi["simTicks"]) / int(roi["simFreq"])
    energy_pj = 0.0
    power_mw = 0.0
    for rank in range(ranks):
        prefix = f"{DRAM}.rank{rank}."
        energy = float(roi[prefix + "totalEnergy"])
        power = float(roi[prefix + "averagePower"])
        components = sum(float(roi[prefix + key]) for key in ENERGIES)
        if not math.isclose(components, energy, abs_tol=0.1, rel_tol=1e-8):
            raise ValueError(f"Energy component mismatch in rank {rank}")
        if not math.isclose(energy * 1e-9 / seconds, power, abs_tol=1e-5):
            raise ValueError(f"Power and interval length disagree in rank {rank}")
        energy_pj += energy
        power_mw += power
    return energy_pj / 1e6, power_mw / 1000


def measure(reference, out, width, pattern, gem5):
    out.mkdir(parents=True)
    ref_roi, _ = stats_blocks(reference)
    start = int(ref_roi["finalTick"]) - int(ref_roi["simTicks"])
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.optionxform = str
    cfg.read(reference / "config.ini")
    core = cfg["board.processor.cores.core"]
    guest_commands = [section["cmd"] for section in cfg.values() if "cmd" in section]
    if len(guest_commands) != 1:
        raise ValueError(f"Expected a single workload in {reference}")
    guest, *args = shlex.split(guest_commands[0])
    if args != ["--kib", "64", "3", pattern] or core["commitWidth"] != str(width):
        raise ValueError(f"Unexpected reference configuration in {reference}")
    command = [
        str(gem5), f"--outdir={out}", str(Path(__file__).resolve()), str(start - 1),
        "--isa", "riscv", "--cpu", "o3", "--binary", guest, "--kib", "64",
        "--passes", "3", "--access-pattern", pattern, "--l1d-size", "32KiB",
        "--hybrid-prefetch", "--no-l2-prefetch", "--o3-iq-entries", "128",
        "--o3-lq-entries", "64", "--o3-rob-entries", "384",
        "--o3-issue-width", "8", "--o3-commit-width", str(width),
    ]
    log_path = out / "run.log"
    with log_path.open("w") as log:
        proc = subprocess.run(command, cwd=ROOT, stdout=log, stderr=subprocess.STDOUT)
    if proc.returncode:
        raise RuntimeError(f"Simulation exited with {proc.returncode}: {log_path}")
    before, roi, after = stats_blocks(out)
    if int(before["finalTick"]) != start - 1:
        raise ValueError(f"DRAMPower pre-ROI dump missing in {out}")
    reference_config = (reference / "config.ini").read_bytes()
    if (out / "config.ini").read_bytes() != reference_config:
        raise ValueError(f"Configuration drift in {out}")
    for key in ("simTicks", "simFreq", "finalTick", "simInsts", "simOps",
                "board.processor.cores.core.ipc", "board.processor.cores.core.cpi",
                DRAM + ".readBursts", DRAM + ".writeBursts"):
        if roi.get(key) != ref_roi.get(key):
            raise ValueError(f"ROI changed for {key} in {out}")
    guest_line = f"roi_memory_bench kib=64 passes=3 pattern={pattern} reads=24576 checksum=14818408186179997696"
    exit_line = f"Exiting @ tick {after['finalTick']} because exiting with last active thread context; code=0"
    log_lines = log_path.read_text().splitlines()
    if guest_line not in log_lines or log_lines[-1] != exit_line:
        raise ValueError(f"Incomplete workload in {out}")
    ranks = int(cfg[DRAM]["ranks_per_channel"])
    energy_uj, power_w = rank_energy(roi, ranks)
    return {
        "pattern": pattern, "commit_width": width, "ranks": ranks,
        "pre_dump_tick": start - 1, "roi_start_tick": start,
        "roi_end_tick": int(roi["finalTick"]),
        "roi_us": 1e6 * int(roi["simTicks"]) / int(roi["simFreq"]),
        "energy_uJ": energy_uj, "mean_power_W": power_w,
        "read_bursts": int(roi.get(DRAM + ".readBursts", 0)),
        "write_bursts": int(roi.get(DRAM + ".writeBursts", 0)),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sweep", type=Path, help="directory printed by --commit-sweep")
    reference = parser.parse_args().sweep.resolve()
    gem5 = Path(os.environ.get("GEM5_BIN", ROOT / "gem5/build/RISCV/gem5.opt")).resolve()
    parent = ROOT / "results/phase05_dram"
    parent.mkdir(parents=True, exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix="run-", dir=parent))
    print(f"DRAM energy sweep: {out}", flush=True)
    rows = []
    for pattern in ("sequential", "strided", "random"):
        for width in (4, 8, 16):
            case = Path(f"commit-{width}") / pattern
            row = measure(reference / case, out / case, width, pattern, gem5)
            rows.append(row)
            print(f"{pattern} width {width}: {row['energy_uJ']:.6f} uJ, "
                  f"{row['mean_power_W']:.6f} W", flush=True)
    (out / "energy.json").write_text(json.dumps({
        "reference_sweep": str(reference), "rows": rows,
    }, indent=2) + "\n")


if __name__ == "__m5_main__":
    import m5.stats

    # Flush buffered DRAM commands up to the tick before the guest resets stats.
    m5.stats.schedEvent(True, False, int(sys.argv.pop(1)), 0)
    runpy.run_path(str(CONFIG), run_name="__m5_main__")
elif __name__ == "__main__":
    main()
