#!/usr/bin/env python3
"""Archive Phase02 ROI runs and estimate L1D energy/area with bundled CACTI 6.5."""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import json
import re
import shlex
import shutil
import subprocess
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
PHASE02 = ROOT / "results/phase02_roi/run-20261129T143824-g8nJr0"
CACTI_SRC = ROOT / "gem5/ext/mcpat/cacti"
GEM5_BIN = ROOT / "gem5/build/RISCV/gem5.opt"
GEM5_CONFIG = ROOT / "configs/basic/cache_validation.py"
BENCH = PHASE02 / "memory_roi_bench"
BENCH_SRC = ROOT / "benchmarks/source/memory_roi_bench.c"
EXPECTED = {
    "benchmark_sha256": "38a9017c09fba971d8eec4096c47edb2396adaa05ab86c75a6697fab478f2c22",
    "gem5_config_sha256": "cc235d630c746c745df5670a5f0a06accf6200437ee2acf1bae8efa90bcf8ae2",
    "benchmark_source_sha256": "3af346f3b3f85775a6aae9d69914ae1479832b532c66824beb333215bcd67c9b",
    "gem5_commit": "fed0e07e930fecf1e73dce94dd44e69a5bf70c46",
}
PATTERNS = ("sequential", "strided", "random")
SIZES = (16, 32)
TICKS_PER_SECOND = 1_000_000_000_000
MODEL_SOURCES = (
    "area.cc", "bank.cc", "mat.cc", "main.cc", "Ucache.cc", "io.cc",
    "technology.cc", "basic_circuit.cc", "parameter.cc", "decoder.cc",
    "component.cc", "uca.cc", "subarray.cc", "wire.cc", "htree2.cc",
    "cacti_interface.cc", "router.cc", "nuca.cc", "crossbar.cc", "arbiter.cc",
)


def sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def replace_once(text: str, old: str, new: str) -> str:
    count = text.count(old)
    if count != 1:
        raise RuntimeError(f"Expected exactly one occurrence of {old!r}; found {count}")
    return text.replace(old, new)


def parse_stats(path: Path) -> dict[str, float]:
    text = path.read_text(errors="replace")
    begin = "---------- Begin Simulation Statistics ----------"
    end = "---------- End Simulation Statistics"
    if begin not in text or end not in text:
        raise RuntimeError(f"Missing gem5 statistics block in {path}")
    block = text.split(begin, 1)[1].split(end, 1)[0]
    values: dict[str, float] = {}
    pattern = re.compile(r"^(\S+)\s+([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:[eE][-+]?\d+)?)\s+#")
    for line in block.splitlines():
        match = pattern.match(line)
        if match:
            values[match.group(1)] = float(match.group(2))
    return values


def parse_ini(path: Path) -> dict[str, dict[str, str]]:
    sections: dict[str, dict[str, str]] = {}
    current = ""
    for line in path.read_text(errors="replace").splitlines():
        line = line.strip()
        if line.startswith("[") and line.endswith("]"):
            current = line[1:-1]
            sections[current] = {}
        elif current and "=" in line and not line.startswith("#"):
            key, value = line.split("=", 1)
            sections[current][key.strip()] = value.strip()
    return sections


def stat(stats: dict[str, float], key: str, default: float | None = None) -> float:
    if key in stats:
        return stats[key]
    if default is not None:
        return default
    raise RuntimeError(f"Missing gem5 statistic: {key}")


def parse_cacti(path: Path) -> dict[str, float]:
    text = path.read_text(errors="replace")
    fields = {
        "size_bytes": r"Total cache size \(bytes\):\s*([0-9.eE+-]+)",
        "associativity": r"Associativity:\s*([0-9.eE+-]+)",
        "block_bytes": r"Block size \(bytes\):\s*([0-9.eE+-]+)",
        "technology_nm": r"Technology size \(nm\):\s*([0-9.eE+-]+)",
        "read_nj": r"Total dynamic read energy per access \(nJ\):\s*([0-9.eE+-]+)",
        "write_nj": r"Total dynamic write energy per access \(nJ\):\s*([0-9.eE+-]+)",
        "subthreshold_leakage_mw": r"Total leakage power of a bank \(mW\):\s*([0-9.eE+-]+)",
        "gate_leakage_mw": r"Total gate leakage power of a bank \(mW\):\s*([0-9.eE+-]+)",
        "access_ns": r"Access time \(ns\):\s*([0-9.eE+-]+)",
        "cycle_ns": r"Cycle time \(ns\):\s*([0-9.eE+-]+)",
    }
    out: dict[str, float] = {}
    for key, pattern in fields.items():
        match = re.search(pattern, text)
        if not match:
            raise RuntimeError(f"Cannot parse CACTI output field {key} in {path}")
        out[key] = float(match.group(1))
    dims = re.search(r"Cache height x width \(mm\):\s*([0-9.eE+-]+)\s*x\s*([0-9.eE+-]+)", text)
    tag = re.search(r"^Tag size\s*:\s*([0-9.eE+-]+)", text, re.MULTILINE)
    if not dims or not tag:
        raise RuntimeError(f"Cannot parse CACTI dimensions or tag width in {path}")
    out["height_mm"], out["width_mm"] = float(dims.group(1)), float(dims.group(2))
    out["area_mm2"] = out["height_mm"] * out["width_mm"]
    out["leakage_total_mw"] = out["subthreshold_leakage_mw"] + out["gate_leakage_mw"]
    out["tag_bits"] = float(tag.group(1))
    return out


def parse_cacti_csv(path: Path) -> dict[str, float]:
    lines = [line for line in path.read_text(errors="replace").splitlines() if line.strip()]
    if len(lines) < 2:
        raise RuntimeError(f"Missing CACTI CSV summary row in {path}")
    headers = [field.strip() for field in lines[0].split(",") if field.strip()]
    values = [field.strip() for field in lines[1].split(",") if field.strip()]
    if len(headers) != len(values):
        raise RuntimeError(f"Malformed CACTI CSV summary in {path}")
    row = dict(zip(headers, values))
    return {
        "read_nj": float(row["Dynamic read energy (nJ)"]),
        "write_nj": float(row["Dynamic write energy (nJ)"]),
        "leakage_total_mw": float(row["Standby leakage per bank(mW)"]),
        "area_mm2": float(row["Area (mm2)"]),
    }


def model_config(template: str, size_kib: int) -> str:
    tag_bits = 17 if size_kib == 16 else 16
    config = template
    replacements = (
        ("-size (bytes) 1073741824", f"-size (bytes) {size_kib * 1024}"),
        ("-technology (u) 0.022", "-technology (u) 0.032"),
        ("-operating temperature (K) 360", "-operating temperature (K) 300"),
        ('-Add ECC - "true"', '-Add ECC - "false"'),
        ("-output/input bus width 512", "-output/input bus width 64"),
        ('-tag size (b) "default"', f"-tag size (b) {tag_bits}"),
    )
    for old, new in replacements:
        config = replace_once(config, old, new)
    return config


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output-dir", type=Path, help="new directory under results/phase05_cache_power")
    args = parser.parse_args()

    expected_paths = (
        (BENCH, EXPECTED["benchmark_sha256"], "memory_roi_bench"),
        (BENCH_SRC, EXPECTED["benchmark_source_sha256"], "memory_roi_bench.c"),
    )
    for path, expected_hash, label in expected_paths:
        if not path.is_file() or sha256(path) != expected_hash:
            raise RuntimeError(f"{label} is missing or its SHA-256 differs from the Phase02/03 source run")
    setup = PHASE02 / "setup.log"
    setup_text = setup.read_text(errors="replace") if setup.is_file() else ""
    if EXPECTED["gem5_commit"] not in setup_text or EXPECTED["gem5_config_sha256"] not in setup_text:
        raise RuntimeError("Phase02 setup.log does not match the recorded source/config hashes")

    output_root = (ROOT / "results/phase05_cache_power").resolve()
    if args.output_dir:
        out_dir = args.output_dir.expanduser().resolve()
        try:
            out_dir.relative_to(output_root)
        except ValueError as exc:
            raise RuntimeError("--output-dir must be under results/phase05_cache_power") from exc
    else:
        stamp = dt.datetime.now(dt.timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        out_dir = output_root / f"run-{stamp}"
    out_dir.mkdir(parents=True, exist_ok=False)

    inputs = out_dir / "inputs"
    raw = out_dir / "raw"
    model_inputs = inputs / "cacti"
    model_outputs = raw / "cacti"
    gem5_inputs = inputs / "gem5"
    tool_dir = out_dir / "tool"
    for path in (model_inputs, model_outputs, gem5_inputs, tool_dir):
        path.mkdir(parents=True, exist_ok=True)

    for source, name in (
        (BENCH, "memory_roi_bench"),
        (BENCH_SRC, "memory_roi_bench.c"),
        (setup, "phase02_setup.log"),
        (ROOT / "results/phase03_cpu/issue-20261129T151745-I1Qo1Y/setup.log", "phase03_issue_setup.log"),
    ):
        if source.is_file():
            shutil.copy2(source, gem5_inputs / name)
    shutil.copy2(CACTI_SRC / "cache.cfg", model_inputs / "cache.cfg.template")

    source_files = [CACTI_SRC / name for name in MODEL_SOURCES]
    source_files += sorted(CACTI_SRC.glob("*.h"))
    source_hashes = {str(path.relative_to(ROOT)): sha256(path) for path in source_files}
    cxx = shutil.which("g++")
    if not cxx:
        raise RuntimeError("g++ was not found; no packages are installed by this script")
    compiler = subprocess.run([cxx, "--version"], check=True, capture_output=True, text=True).stdout.splitlines()[0]
    binary = tool_dir / "cacti"
    build_command = [
        cxx, "-Wno-unknown-pragmas", "-O3", "-DNTHREADS=1", "-I", str(CACTI_SRC),
        *[str(path) for path in source_files if path.suffix == ".cc"],
        "-o", str(binary), "-lm", "-pthread",
    ]
    with (tool_dir / "build.log").open("w") as log:
        subprocess.run(build_command, cwd=CACTI_SRC, stdout=log, stderr=subprocess.STDOUT, check=True)
    (tool_dir / "build_command.txt").write_text(shlex.join(build_command) + "\n")
    (tool_dir / "source_hashes.json").write_text(json.dumps(source_hashes, indent=2) + "\n")
    (tool_dir / "build_info.json").write_text(json.dumps({
        "compiler": compiler, "source_hashes": source_hashes, "binary_sha256": sha256(binary)
    }, indent=2) + "\n")

    template = (CACTI_SRC / "cache.cfg").read_text()
    models: dict[int, dict[str, float]] = {}
    for size in SIZES:
        cfg = model_inputs / f"l1d_{size}KiB_32nm.cfg"
        cfg.write_text(model_config(template, size))
        model_work = model_outputs / f"l1d_{size}KiB"
        model_work.mkdir(parents=True, exist_ok=False)
        output = model_work / "stdout.txt"
        with output.open("w") as stream:
            subprocess.run([str(binary), "-infile", str(cfg)], cwd=model_work, stdout=stream,
                           stderr=subprocess.STDOUT, check=True)
        model = parse_cacti(output)
        csv_model = parse_cacti_csv(model_work / "out.csv")
        if abs(csv_model["leakage_total_mw"] - model["leakage_total_mw"]) > 1e-4:
            raise RuntimeError(f"CACTI CSV leakage does not reconcile for {size}KiB")
        if abs(csv_model["area_mm2"] - model["area_mm2"]) > 1e-4:
            raise RuntimeError(f"CACTI CSV area does not reconcile for {size}KiB")
        models[size] = model
        models[size]["area_mm2"] = csv_model["area_mm2"]
        expected = {
            "size_bytes": size * 1024,
            "associativity": 8,
            "block_bytes": 64,
            "technology_nm": 32,
            "tag_bits": 17 if size == 16 else 16,
        }
        for key, value in expected.items():
            if models[size][key] != value:
                raise RuntimeError(f"CACTI input validation failed for {size}KiB: {key}")

    rows: list[dict[str, Any]] = []
    commands: dict[str, str] = {}
    checksum: str | None = None
    for pattern in PATTERNS:
        for size in SIZES:
            run_name = f"data-64KiB-l1d-{size}KiB"
            source_run = PHASE02 / pattern / run_name / "no-l2"
            log_text = (source_run / "run.log").read_text(errors="replace")
            command = next((line for line in log_text.splitlines() if line.startswith("command line:")), "")
            expected_args = f"--kib 64 --passes 3 --access-pattern {pattern} --l1d-size {size}KiB --hybrid-prefetch --no-l2-prefetch"
            if expected_args not in command or "--cpu " in command:
                raise RuntimeError(f"Unexpected Phase02 command for {pattern}/{size}KiB")
            commands[f"{pattern}/{size}KiB"] = command

            roi = re.search(r"roi_memory_bench kib=(\d+) passes=(\d+) pattern=(\w+) reads=(\d+) checksum=(\d+)", log_text)
            if not roi:
                raise RuntimeError(f"Missing ROI workload line in {source_run / 'run.log'}")
            kib, passes, observed_pattern, program_reads, observed_checksum = roi.groups()
            if (int(kib), int(passes), observed_pattern, int(program_reads)) != (64, 3, pattern, 24576):
                raise RuntimeError(f"Unexpected ROI benchmark signature in {source_run / 'run.log'}")
            if checksum is None:
                checksum = observed_checksum
            elif checksum != observed_checksum:
                raise RuntimeError("ROI checksum differs among the six runs")

            sections = parse_ini(source_run / "config.ini")
            l1d = sections.get("board.cache_hierarchy.l1dcaches", {})
            l1d_tags = sections.get("board.cache_hierarchy.l1dcaches.tags", {})
            l1i = sections.get("board.cache_hierarchy.l1icaches", {})
            l2 = sections.get("board.cache_hierarchy.l2cache", {})
            if int(l1d.get("size", "-1")) != size * 1024:
                raise RuntimeError("gem5 L1D size does not match the sweep")
            if int(l1d.get("assoc", "-1")) != 8 or int(l1d_tags.get("block_size", "-1")) != 64:
                raise RuntimeError("gem5 L1D associativity or line size changed")
            if int(l1i.get("size", "-1")) != 32768 or int(l2.get("size", "-1")) != 262144:
                raise RuntimeError("gem5 fixed L1I/L2 configuration changed")

            stats_path = source_run / "stats.txt"
            stats = parse_stats(stats_path)
            ticks = int(stat(stats, "simTicks"))
            duration_s = ticks / TICKS_PER_SECOND
            if abs(duration_s - stat(stats, "simSeconds")) > 1e-6:
                raise RuntimeError(f"ROI ticks/time mismatch in {stats_path}")

            reads = int(stat(stats, "board.cache_hierarchy.l1dcaches.ReadReq.accesses::total", 0))
            writes = int(stat(stats, "board.cache_hierarchy.l1dcaches.WriteReq.accesses::total", 0))
            demand = int(stat(stats, "board.cache_hierarchy.l1dcaches.demandAccesses::total"))
            overall = int(stat(stats, "board.cache_hierarchy.l1dcaches.overallAccesses::total"))
            misses = int(stat(stats, "board.cache_hierarchy.l1dcaches.demandMisses::total"))
            read_misses = int(stat(stats, "board.cache_hierarchy.l1dcaches.ReadReq.misses::total", 0))
            write_misses = int(stat(stats, "board.cache_hierarchy.l1dcaches.WriteReq.misses::total", 0))
            if reads + writes != demand or demand != overall:
                raise RuntimeError(f"L1D request counters do not reconcile in {stats_path}")

            raw_run = raw / "gem5" / pattern / run_name / "no-l2"
            raw_run.mkdir(parents=True, exist_ok=False)
            for filename in ("config.ini", "config.json", "stats.txt", "run.log"):
                shutil.copy2(source_run / filename, raw_run / filename)
            for filename in ("citations.bib",):
                if (source_run / filename).is_file():
                    shutil.copy2(source_run / filename, raw_run / filename)

            model = models[size]
            dynamic_nj = reads * model["read_nj"] + writes * model["write_nj"]
            leakage_nj = model["leakage_total_mw"] * duration_s * 1_000_000
            total_nj = dynamic_nj + leakage_nj
            duration_us = duration_s * 1_000_000
            rows.append({
                "pattern": pattern, "l1d_kib": size, "roi_ticks": ticks, "roi_time_us": duration_us,
                "instructions": int(stat(stats, "simInsts")),
                "cycles": int(stat(stats, "board.processor.cores.core.numCycles")),
                "ipc": stat(stats, "board.processor.cores.core.ipc"),
                "cpi": stat(stats, "board.processor.cores.core.cpi"),
                "l1d_read_requests": reads, "l1d_write_requests": writes,
                "l1d_demand_accesses": demand, "l1d_demand_misses": misses,
                "l1d_read_misses": read_misses, "l1d_write_misses": write_misses,
                "cacti_read_energy_nj_per_access": model["read_nj"],
                "cacti_write_energy_nj_per_access": model["write_nj"],
                "cacti_subthreshold_leakage_mw": model["subthreshold_leakage_mw"],
                "cacti_gate_leakage_mw": model["gate_leakage_mw"],
                "cacti_total_leakage_mw": model["leakage_total_mw"],
                "dynamic_energy_uj": dynamic_nj / 1000,
                "leakage_energy_uj": leakage_nj / 1000,
                "demand_plus_leakage_energy_uj": total_nj / 1000,
                "average_demand_plus_leakage_power_mw": total_nj / duration_us,
                "cacti_area_mm2": model["area_mm2"],
                "cacti_access_time_ns": model["access_ns"],
                "cacti_cycle_time_ns": model["cycle_ns"],
                "cacti_tag_bits": int(model["tag_bits"]),
            })

    with (out_dir / "metrics.csv").open("w", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)

    comparison: dict[str, Any] = {}
    for pattern in PATTERNS:
        r16 = next(row for row in rows if row["pattern"] == pattern and row["l1d_kib"] == 16)
        r32 = next(row for row in rows if row["pattern"] == pattern and row["l1d_kib"] == 32)
        comparison[pattern] = {
            "time_change_16_to_32_percent": (r32["roi_time_us"] / r16["roi_time_us"] - 1) * 100,
            "demand_miss_change_16_to_32": r32["l1d_demand_misses"] - r16["l1d_demand_misses"],
            "energy_change_16_to_32_percent": (r32["demand_plus_leakage_energy_uj"] / r16["demand_plus_leakage_energy_uj"] - 1) * 100,
            "average_power_change_16_to_32_percent": (r32["average_demand_plus_leakage_power_mw"] / r16["average_demand_plus_leakage_power_mw"] - 1) * 100,
        }

    metadata = {
        "created_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
        "scope": "CACTI estimate of L1D demand lookup energy plus whole-bank subthreshold and gate leakage during the gem5 ROI",
        "model": {
            "tool": "CACTI 6.5 bundled with gem5/ext/mcpat",
            "source_commit": EXPECTED["gem5_commit"],
            "technology": "32nm ITRS high-performance cells and peripherals",
            "temperature_k": 300,
            "cache": {
                "block_bytes": 64, "associativity": 8, "banks": 1, "ports": "1 read/write",
                "cache_model": "UCA", "data_bus_width_bits": 64, "ecc": False,
                "tag_bits": {"16KiB": 17, "32KiB": 16},
                "tag_width_is_assumption": True,
                "tag_formula": "model assumption: 28-bit physical address width inferred from 256MiB board range, minus line-offset and set-index bits; actual address-bus width is not measured",
                "optimization_target": "ED^2 from the bundled cache.cfg template",
            },
            "results": models,
        },
        "workload": {
            "binary": str(BENCH), "binary_sha256": sha256(BENCH),
            "binary_sha256_expected_and_phase03": EXPECTED["benchmark_sha256"],
            "roi_instructions": 116771, "working_set_kib": 64, "passes": 3,
            "reads_reported_by_workload": 24576, "checksum": checksum, "patterns": list(PATTERNS),
        },
        "gem5": {
            "version": "26.0.0.0", "commit": EXPECTED["gem5_commit"],
            "cpu": "TimingSimpleCPU (cache_validation.py default)", "frequency_hz": 1_000_000_000,
            "l1i_bytes": 32768, "l2_bytes": 262144, "l2_prefetch": "disabled",
            "l1d_prefetch": "default StridePrefetcher enabled",
            "l1i_prefetch": "Tagged degree-1 next-line enabled in hybrid mode",
            "gem5_binary_sha256": sha256(GEM5_BIN),
            "phase02_config_sha256_recorded_in_setup_log": EXPECTED["gem5_config_sha256"],
            "benchmark_source_sha256": sha256(BENCH_SRC),
        },
        "source_runs": {"phase02_root": str(PHASE02), "commands": commands},
        "comparison_16_to_32": comparison,
        "energy_formula": {
            "dynamic_nj": "ReadReq.accesses::total * CACTI Total dynamic read energy per access + WriteReq.accesses::total * CACTI Total dynamic write energy per access",
            "leakage_nj": "(CACTI Total leakage power of a bank + Total gate leakage power of a bank), both in mW, * ROI time (s) * 1e6",
            "total_nj": "dynamic_nj + leakage_nj",
            "average_power_mw": "total_nj / ROI time (us)",
        },
        "excluded_activity": [
            "L1D prefetch lookups and prefetch-triggered line fills",
            "cache-line refill/write allocation writes on demand misses",
            "writebacks, snoop/coherence traffic, and all L2/DRAM/CPU energy",
        ],
        "raw_inputs": "First gem5 statistics block only (the m5_reset_stats/m5_dump_stats ROI), archived under raw/gem5.",
    }
    (out_dir / "summary.json").write_text(json.dumps(metadata, indent=2) + "\n")

    (out_dir / "README.md").write_text(
        "# Phase05 CACTI L1D run\n\n"
        "Reproduce from the workspace root with:\n\n"
        "    python3 scripts/run_phase05_cache_model.py\n\n"
        "The command archives six Phase02 ROI runs, their resolved config.ini files and commands, builds bundled CACTI 6.5, generates two inputs, "
        "runs both models, and writes metrics.csv and summary.json.\n\n"
        "Energy scope: demand ReadReq/WriteReq array lookup energy plus CACTI whole-bank subthreshold and gate leakage "
        "during the gem5 ROI. It excludes prefetch lookups, refill/write-allocation writes, writebacks, "
        "snoops, L2, DRAM, and CPU energy. These are model estimates, not silicon measurements.\n\n"
        "CACTI: 32nm ITRS high-performance, 300K, one-bank UCA, 8-way, 64B line, 64-bit data bus, "
        "no ECC. Tag widths of 17 and 16 bits assume a 28-bit physical address derived from the 256MiB range; gem5 does not provide a measured physical address-bus width here. "
        "The bundled template selects ED^2 optimization.\n"
    )

    manifest = []
    for path in sorted(out_dir.rglob("*")):
        if path.is_file() and path.name != "manifest.sha256":
            manifest.append(f"{sha256(path)}  {path.relative_to(out_dir)}")
    (out_dir / "manifest.sha256").write_text("\n".join(manifest) + "\n")

    print(f"Phase05 CACTI results: {out_dir}")
    print("pattern       L1D  time_us  misses  dyn_uJ  leak_uJ  total_uJ  avg_mW  area_mm2")
    for row in rows:
        print(
            f"{row['pattern']:<12} {row['l1d_kib']:>3} "
            f"{row['roi_time_us']:>8.3f} {row['l1d_demand_misses']:>7} "
            f"{row['dynamic_energy_uj']:>7.3f} {row['leakage_energy_uj']:>8.3f} "
            f"{row['demand_plus_leakage_energy_uj']:>8.3f} "
            f"{row['average_demand_plus_leakage_power_mw']:>7.3f} "
            f"{row['cacti_area_mm2']:>8.5f}"
        )


if __name__ == "__main__":
    main()
