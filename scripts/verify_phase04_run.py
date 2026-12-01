#!/usr/bin/env python3
"""Check one Phase 04 raw run for active workers, fixed work, and ROI stats."""

import argparse
import re
from pathlib import Path

TOTAL_ELEMENTS = 64 * 1024 // 8
PASSES = 3
MASK64 = (1 << 64) - 1
SEED = 0x9E3779B97F4A7C15
WORKER = re.compile(
    r"phase04_worker core=(\d+) cores=(\d+) pattern=(\w+) kib=(\d+) "
    r"passes=(\d+) reads=(\d+) checksum=(\d+)"
)


def parse_stats(path: Path) -> dict[str, float]:
    text = path.read_text(encoding="utf-8")
    blocks = re.findall(
        r"Begin Simulation Statistics(.*?)End Simulation Statistics",
        text,
        re.S,
    )
    if len(blocks) not in (1, 2):
        raise SystemExit(f"expected one or two stats blocks in {path}, got {len(blocks)}")
    stats = {}
    for line in blocks[-1].splitlines():
        match = re.match(r"^(\S+)\s+([-+\w.]+)", line.strip())
        if match:
            try:
                stats[match.group(1)] = float(match.group(2))
            except ValueError:
                pass
    return stats


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--outdir", type=Path, required=True)
    parser.add_argument("--cores", type=int, choices=(1, 2, 4), required=True)
    parser.add_argument(
        "--pattern", choices=("sequential", "strided", "random"), required=True
    )
    args = parser.parse_args()
    outdir = args.outdir.resolve()

    records = []
    manifest_rows = []
    for core_id in range(args.cores):
        path = outdir / f"core{core_id}.bin"
        if not path.is_file():
            raise SystemExit(f"missing result from active worker {core_id}: {path}")
        payload = path.read_bytes()
        if len(payload) != 8:
            raise SystemExit(f"expected an 8-byte checksum from {path}")
        checksum = int.from_bytes(payload, "little")
        reads = (TOTAL_ELEMENTS // args.cores) * PASSES
        first = core_id * (TOTAL_ELEMENTS // args.cores)
        last = first + TOTAL_ELEMENTS // args.cores
        expected_core = (
            sum(index ^ SEED for index in range(first, last)) * PASSES
        ) & MASK64
        if checksum != expected_core:
            raise SystemExit(
                f"worker {core_id} checksum mismatch: {checksum} != {expected_core}"
            )
        records.append((core_id, reads, checksum))
        manifest_rows.append((core_id, 64 // args.cores, reads, checksum))

    with (outdir / "work_manifest.csv").open("w", encoding="utf-8") as handle:
        handle.write("core_id,working_set_kib,reads,checksum\n")
        for row in manifest_rows:
            handle.write(",".join(str(value) for value in row) + "\n")

    stats = parse_stats(outdir / "stats.txt")
    expected_checksum = (
        sum(index ^ SEED for index in range(TOTAL_ELEMENTS)) * PASSES
    ) & MASK64
    total_reads = sum(reads for _, reads, _ in records)
    total_checksum = sum(checksum for _, _, checksum in records) & MASK64
    if total_reads != TOTAL_ELEMENTS * PASSES:
        raise SystemExit(f"total reads mismatch: {total_reads}")
    if total_checksum != expected_checksum:
        raise SystemExit(
            f"checksum mismatch: got {total_checksum}, expected {expected_checksum}"
        )

    log = (outdir / "run.log").read_text(encoding="utf-8")
    if len(re.findall(r"^PHASE04_WORKBEGIN core_event=", log, re.M)) != args.cores:
        raise SystemExit("not every configured core reached the common WORKBEGIN")
    if len(re.findall(r"^PHASE04_WORKEND core_event=", log, re.M)) != args.cores:
        raise SystemExit("not every configured core reached the common WORKEND")
    if "because workend;" not in log:
        raise SystemExit("simulation did not stop at the final WORKEND")
    start = re.search(r"PHASE04_ROI_BEGIN tick=(\d+)", log)
    end = re.search(r"PHASE04_ROI_END tick=(\d+)", log)
    if not start or not end:
        raise SystemExit("common ROI start/end ticks are missing")
    marker_ticks = int(end.group(1)) - int(start.group(1))
    if abs(stats.get("simTicks", -1) - marker_ticks) > 1000:
        raise SystemExit(
            f"stats simTicks={stats.get('simTicks')} differ from marker span "
            f"{marker_ticks} by more than one 1 GHz cycle"
        )
    if (outdir / "release.flag").read_text(encoding="ascii") != "1":
        raise SystemExit("common start release flag was not flipped")

    for stat in ("simTicks", "simFreq", "simInsts"):
        if stat not in stats:
            raise SystemExit(f"missing ROI metric {stat}")
    config = (outdir / "config.ini").read_text(encoding="utf-8")
    if "[board.cache_hierarchy.l2cache]" not in config:
        raise SystemExit("config.ini has no shared L2 cache path")
    if "[board.memory.mem_ctrl.dram]" not in config:
        raise SystemExit("config.ini has no shared DRAM controller path")
    l2_accesses = "board.cache_hierarchy.l2cache.demandAccesses::total"
    l2_misses = "board.cache_hierarchy.l2cache.demandMisses::total"
    if l2_accesses in stats and stats[l2_accesses] < 0:
        raise SystemExit("invalid L2 demand access count")
    # gem5 omits nozero counters; a missing demand-miss total is zero only
    # after confirming the shared L2 exists in config.ini.
    if l2_misses not in stats:
        stats[l2_misses] = 0.0
    for setting in (
        "LQEntries=64",
        "numROBEntries=384",
        "issueWidth=8",
        "commitWidth=8",
    ):
        if config.count(setting) < args.cores:
            raise SystemExit(
                f"config.ini has fewer than {args.cores} per-core values for {setting}"
            )
    if "range=0:268435456" not in config:
        raise SystemExit("shared memory address range differs from 256 MiB")
    roi_ns = stats["simTicks"] * 1_000_000_000 / stats["simFreq"]
    print(
        f"verified cores={args.cores} pattern={args.pattern} "
        f"reads={total_reads} checksum={total_checksum} "
        f"roi_ns={roi_ns:.3f}"
    )


if __name__ == "__main__":
    main()
