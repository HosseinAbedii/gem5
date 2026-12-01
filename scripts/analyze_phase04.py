#!/usr/bin/env python3
"""Generate a CSV summary from a completed Phase 04 multicore sweep."""

import csv
import re
import sys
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
    if not blocks:
        raise SystemExit(f"no stats block in {path}")
    stats = {}
    for line in blocks[-1].splitlines():
        match = re.match(r"^(\S+)\s+([-+\w.]+)", line.strip())
        if match:
            try:
                stats[match.group(1)] = float(match.group(2))
            except ValueError:
                pass
    return stats


def read_case(path: Path) -> dict:
    match_path = re.search(r"/(baseline|l2-32k)/cores-(\d+)/(\w+)$", path.as_posix())
    if not match_path:
        raise SystemExit(f"unexpected run path: {path}")
    group, cores_s, pattern = match_path.groups()
    cores = int(cores_s)
    l2_kib = 32 if group == "l2-32k" else 256
    checksums = []
    reads_per_core = (TOTAL_ELEMENTS // cores) * PASSES
    for core_id in range(cores):
        payload = (path / f"core{core_id}.bin").read_bytes()
        if len(payload) != 8:
            raise SystemExit(f"invalid checksum result: {path}/core{core_id}.bin")
        checksums.append(int.from_bytes(payload, "little"))
    total_reads = reads_per_core * cores
    checksum = sum(checksums) & MASK64
    expected = (
        sum(index ^ SEED for index in range(TOTAL_ELEMENTS)) * PASSES
    ) & MASK64
    if total_reads != TOTAL_ELEMENTS * PASSES or checksum != expected:
        raise SystemExit(f"work/checksum mismatch: {path}")

    stats = parse_stats(path / "stats.txt")
    get = lambda key: stats.get(key, 0.0)
    sim_ticks = get("simTicks")
    sim_freq = get("simFreq")
    seconds = sim_ticks / sim_freq
    return {
        "group": group,
        "cores": cores,
        "pattern": pattern,
        "l2_kib": l2_kib,
        "roi_ticks": int(sim_ticks),
        "roi_ns": seconds * 1e9,
        "roi_cycles_1ghz": seconds * 1e9,
        "simInsts": int(get("simInsts")),
        "total_reads": total_reads,
        "checksum": checksum,
        "l2_demand_misses": int(
            get("board.cache_hierarchy.l2cache.demandMisses::total")
        ),
        "l2_demand_accesses": int(
            get("board.cache_hierarchy.l2cache.demandAccesses::total")
        ),
        "dram_bytes_read": int(get("board.memory.mem_ctrl.dram.dramBytesRead")),
        "dram_bytes_written": int(
            get("board.memory.mem_ctrl.dram.dramBytesWritten")
        ),
        "dram_avg_queue_ticks": get("board.memory.mem_ctrl.dram.avgQLat"),
        "dram_bus_util_percent": get("board.memory.mem_ctrl.dram.busUtil"),
    }


def main() -> None:
    root = Path(sys.argv[1]).resolve()
    paths = sorted(root.glob("baseline/cores-*/*")) + sorted(
        root.glob("l2-32k/cores-*/*")
    )
    rows = [read_case(path) for path in paths if (path / "stats.txt").is_file()]

    for pattern in ("sequential", "strided", "random"):
        ref = next(
            row
            for row in rows
            if row["group"] == "baseline"
            and row["cores"] == 1
            and row["pattern"] == pattern
        )
        baseline4 = next(
            row
            for row in rows
            if row["group"] == "baseline"
            and row["cores"] == 4
            and row["pattern"] == pattern
        )
        for row in rows:
            if row["pattern"] != pattern:
                continue
            if row["group"] == "baseline":
                row["speedup_vs_1core"] = ref["roi_ns"] / row["roi_ns"]
                row["efficiency"] = row["speedup_vs_1core"] / row["cores"]
                row["l2_control_ratio_vs_4core"] = ""
            else:
                row["speedup_vs_1core"] = ""
                row["efficiency"] = ""
                row["l2_control_ratio_vs_4core"] = (
                    baseline4["roi_ns"] / row["roi_ns"]
                )

    fields = [
        "group",
        "cores",
        "pattern",
        "l2_kib",
        "roi_ticks",
        "roi_ns",
        "roi_cycles_1ghz",
        "simInsts",
        "total_reads",
        "checksum",
        "speedup_vs_1core",
        "efficiency",
        "l2_control_ratio_vs_4core",
        "l2_demand_misses",
        "l2_demand_accesses",
        "dram_bytes_read",
        "dram_bytes_written",
        "dram_avg_queue_ticks",
        "dram_bus_util_percent",
    ]
    with (root / "summary.csv").open("w", newline="", encoding="utf-8") as handle:
        writer = csv.DictWriter(handle, fieldnames=fields)
        writer.writeheader()
        writer.writerows(rows)

    print(f"wrote {root / 'summary.csv'}")
    for row in rows:
        print(
            "RESULT "
            + " ".join(
                f"{key}={row[key]}"
                for key in (
                    "group",
                    "cores",
                    "pattern",
                    "roi_ns",
                    "roi_cycles_1ghz",
                    "speedup_vs_1core",
                    "efficiency",
                    "l2_control_ratio_vs_4core",
                    "l2_demand_misses",
                    "dram_bytes_read",
                    "dram_bytes_written",
                    "dram_avg_queue_ticks",
                    "dram_bus_util_percent",
                )
            )
        )


if __name__ == "__main__":
    main()
