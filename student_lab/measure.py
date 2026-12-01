"""Read the correct interval and validate that the guest finished its work."""
import configparser
import json
import subprocess
import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
COURSE_TOOLS = ROOT / "course" if (ROOT / "course").is_dir() else ROOT.parent / "scripts"
sys.path.insert(0, str(COURSE_TOOLS))
from run_phase05_dram_energy import DRAM, rank_energy, stats_blocks

METRICS = {
    "time_us": ("زمان شبیه‌سازی", "µs"), "instructions": ("دستورهای اجراشده", ""),
    "cycles": ("مجموع چرخه‌های هسته", "cycle"), "ipc": ("دستور در چرخه", "IPC"),
    "cpi": ("چرخه برای هر دستور", "CPI"), "l1d_misses": ("خطای تقاضا در L1D", ""),
    "l1d_rate": ("نرخ خطای L1D", "%"), "l1i_misses": ("خطای تقاضا در L1I", ""),
    "l2_accesses": ("دسترسی تقاضا به L2", ""), "l2_misses": ("خطای تقاضا در L2", ""),
    "prefetches": ("درخواست‌های پیش‌واکشی", ""), "mshr_hits": ("ادغام تقاضا در MSHR", ""),
    "mshr_misses": ("خطای تقاضا در MSHR", ""), "iq_full": ("رخداد پرشدن IQ در rename", ""),
    "lq_full": ("رخداد پرشدن LQ در rename", ""), "rob_full": ("رخداد پرشدن ROB در rename", ""),
    "commit_full": ("نمونه‌ها در سقف نهایی‌سازی", ""), "issue_full": ("نمونه‌ها در سقف صدور", ""),
    "no_commit": ("نمونه‌های بدون نهایی‌سازی", ""), "no_issue": ("نمونه‌های بدون صدور", ""),
    "branch_misses": ("انشعاب اشتباه در commit", ""), "dram_bytes": ("ترافیک کنترلر حافظه", "B"),
    "speedup": ("شتاب نسبت به یک هسته", "×"), "efficiency": ("بازده موازی", "%"),
    "energy_uj": ("انرژی مدل DRAM", "µJ"), "power_w": ("توان میانگین DRAM", "W"),
    "cache_nj": ("انرژی مدل L1D", "nJ"), "cache_mw": ("توان میانگین L1D", "mW"),
    "cache_mm2": ("مساحت مدل L1D", "mm²"), "cache_dynamic_nj": ("انرژی پویای دسترسی", "nJ"),
    "cache_leakage_nj": ("انرژی نشتی L1D", "nJ"),
    "area_mm2": ("مساحت سلول‌های دادهٔ کش", "mm²"),
}


def validate_guest(directory, case):
    work, p = case["workload"], case["parameters"]
    log = (directory / "run.log").read_text(errors="replace")
    if work == "parallel_roi":
        verifier = COURSE_TOOLS / "verify_phase04_run.py"
        check = subprocess.run([sys.executable, str(verifier), "--outdir", str(directory), "--cores",
                                str(p["cores"]), "--pattern", p["pattern"]], capture_output=True, text=True)
        if check.returncode:
            raise ValueError(check.stderr.strip() or "حاصل محاسبهٔ یکی از هسته‌ها تأیید نشد")
        return
    if not re.search(r"^LAB_EXIT code=0 tick=\d+ cause=exiting with last active thread context$", log, re.M):
        raise ValueError("خروج موفق برنامهٔ مهمان تأیید نشد")
    words, passes = 128 * p["data_kib"], p["passes"]
    if work == "hello":
        good = "Hello world!" in log.splitlines()
    elif work == "memory_total":
        count = p["working_kib"] * 128
        checksum = (sum(i ^ 0x9E3779B97F4A7C15 for i in range(count)) * passes) % (1 << 64)
        prefix = f"memory_bench kib={p['working_kib']} passes={passes} checksum={checksum} elapsed_ns="
        good = bool(re.search("^"+re.escape(prefix)+r"[1-9]\d*$", log, re.M))
    elif work == "roi":
        checksum = (sum(i ^ 0x9E3779B97F4A7C15 for i in range(words)) * passes) % (1 << 64)
        line = (f"roi_memory_bench kib={p['data_kib']} passes={passes} pattern={p['pattern']} "
                f"reads={words * passes} checksum={checksum}")
        good = line in log.splitlines()
    elif work == "threads":
        good = f"parallel_bench rank=0 workers={p['cores']} sum={words*(words+1)//2*passes}" in log.splitlines()
    else:
        n = p["cores"]
        for i in range(n):
            start, end = words * i // n, words * (i + 1) // n
            expected = (end * (end + 1) - start * (start + 1)) // 2 * passes
            if (directory / f"worker-{i}.txt").read_text().strip() != f"parallel_bench rank={i} workers={n} sum={expected}":
                raise ValueError(f"خروجی پردازهٔ {i} با سهم دادهٔ آن هم‌خوان نیست")
        good = True
    if not good:
        raise ValueError("حاصل محاسبه یا تعداد دسترسی‌های برنامه با ورودی آزمایش هم‌خوان نیست")


def configuration(directory):
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.optionxform = str
    with (directory / "config.ini").open() as f:
        cfg.read_file(f)
    return cfg


def read_case(directory, case):
    validate_guest(directory, case)
    work, p = case["workload"], case["parameters"]
    blocks = stats_blocks(directory)
    allowed = (1, 2) if work == "parallel_roi" else (2,) if work == "roi" else (1,)
    if len(blocks) not in allowed:
        raise ValueError("تعداد بازه‌های آمار با برنامهٔ انتخابی هم‌خوان نیست")
    s = blocks[-1] if work == "parallel_roi" else blocks[0]
    cfg = configuration(directory)
    cores = [k for k in cfg if re.fullmatch(r"board\.processor\.cores\d*\.core", k)]
    if len(cores) != p["cores"]:
        raise ValueError("تعداد هسته‌ها با config.ini هم‌خوان نیست")
    cycles = sum(int(s[k + ".numCycles"]) for k in cores)
    inst, ticks, freq = (int(s[k]) for k in ("simInsts", "simTicks", "simFreq"))
    if min(inst, ticks, freq, cycles) <= 0:
        raise ValueError("بازهٔ آماری خالی است")
    metrics = dict(time_us=ticks * 1e6 / freq, cycles=cycles, instructions=inst,
                   ipc=inst / cycles, cpi=cycles / inst)
    if len(cores) == 1:
        for key in ("ipc", "cpi"):
            if cores[0] + "." + key in s:
                metrics[key] = float(s[cores[0] + "." + key])
    ctrl = "board.memory.mem_ctrl."
    if ctrl + "bytesReadSys" in s and ctrl + "bytesWrittenSys" in s:
        metrics["dram_bytes"] = int(s[ctrl+"bytesReadSys"]) + int(s[ctrl+"bytesWrittenSys"])
    if work == "parallel_roi":
        metrics["dram_bytes"] = int(s.get(DRAM+".dramBytesRead", 0)) + int(s.get(DRAM+".dramBytesWritten", 0))
    if work == "hello":
        return metrics, s
    caches = [k for k in cfg if cfg[k].get("type") == "Cache"]
    l1d = [k for k in caches if ".l1dcaches" in k]
    l1i = [k for k in caches if ".l1icaches" in k]
    l2 = [k for k in caches if ".l2cache" in k or ".extra_l2" in k]
    if len(l1d) != p["cores"] or len(l2) != p["banks"]:
        raise ValueError("تعداد کش‌ها با config.ini هم‌خوان نیست")
    if any(int(cfg[k]["size"]) != p["l1d_kib"] * 1024 for k in l1d) or sum(
        int(cfg[k]["size"]) for k in l2) != p["l2_kib"] * 1024:
        raise ValueError("ظرفیت کش با config.ini هم‌خوان نیست")

    def total(components, counter):
        # gem5 omits zero-valued demand vectors for these instantiated caches.
        return sum(int(s.get(k + "." + counter, 0)) for k in components)

    access = total(l1d, "demandAccesses::total")
    misses = total(l1d, "demandMisses::total")
    metrics.update(l1d_misses=misses, l1d_rate=100 * misses / access if access else None,
                   l1i_misses=total(l1i, "demandMisses::total"), l2_accesses=total(l2, "demandAccesses::total"),
                   l2_misses=total(l2, "demandMisses::total"), prefetches=total(caches, "prefetcher.pfIssued"),
                   mshr_hits=total(l1d, "demandMshrHits::total"), mshr_misses=total(l1d, "demandMshrMisses::total"))
    if p["cpu"] == "o3" and work != "parallel_roi":
        core = cores[0]
        if any(int(cfg[core][k]) != p[field] for k, field in (
            ("commitWidth", "commit_width"), ("issueWidth", "issue_width"), ("LQEntries", "lq"),
            ("numROBEntries", "rob"))) or int(cfg[core+".instQueues"]["numEntries"]) != p["iq"]:
            raise ValueError("تنظیمات O3 با config.ini هم‌خوان نیست")
        for key, name in (("iq_full", "rename.IQFullEvents"), ("lq_full", "rename.LQFullEvents"),
                          ("rob_full", "rename.ROBFullEvents"), ("branch_misses", "commit.branchMispredicts")):
            metrics[key] = int(s.get(core+"."+name, 0))
        for metric, stat, width in (("issue", "numIssuedDist", p["issue_width"]),
                                    ("commit", "commit.numCommittedDist", p["commit_width"])):
            prefix = core + "." + stat + "::"
            if prefix + "samples" in s:
                metrics[metric+"_full"] = int(s.get(prefix + str(width), 0))
                metrics["no_"+metric] = int(s.get(prefix + "0", 0))
    if case["lesson"] == "cacti":
        model = json.loads((ROOT/"assets/cacti/model.json").read_text())["model"]
        c = model["results"][str(p["l1d_kib"])]
        if len(l1d) != 1 or int(cfg[l1d[0]]["assoc"]) != c["associativity"] or int(cfg["board"]["cache_line_size"]) != c["block_bytes"]:
            raise ValueError("هندسهٔ کش با مدل CACTI هم‌خوان نیست")
        reads = total(l1d, "ReadReq.accesses::total")
        writes = total(l1d, "WriteReq.accesses::total")
        dynamic = reads * c["read_nj"] + writes * c["write_nj"]
        leakage = c["leakage_total_mw"] * metrics["time_us"]
        energy = dynamic + leakage
        metrics.update(cache_nj=energy, cache_mw=energy/metrics["time_us"], cache_mm2=c["area_mm2"],
                       cache_dynamic_nj=dynamic, cache_leakage_nj=leakage)
    if case["lesson"] == "area":
        data_bits = sum(int(cfg[k]["size"]) for k in caches) * 8
        metrics["area_mm2"] = data_bits * p["cell_um2"] / 1e6
    return metrics, s


def energy_metrics(path, case, reference, start):
    validate_guest(path, case)
    before, roi, _ = stats_blocks(path)
    if int(before["finalTick"]) != start - 1 or any(roi.get(k) != reference.get(k) for k in
            ("simTicks", "simFreq", "simInsts", "finalTick", DRAM+".readBursts", DRAM+".writeBursts")):
        raise ValueError("بازهٔ انرژی با اجرای مرجع یکسان نیست")
    if (path/"config.ini").read_bytes() != (path.parent/"config.ini").read_bytes():
        raise ValueError("تنظیمات در بازاجرای انرژی تغییر کرده‌اند")
    ranks = int(configuration(path)[DRAM]["ranks_per_channel"])
    energy, power = rank_energy(roi, ranks)
    return dict(energy_uj=energy, power_w=power)


def parallel_comparisons(rows):
    def group(row):
        return tuple(sorted((k, v) for k, v in row["parameters"].items() if k != "cores"))
    baselines = {group(r): r["metrics"]["time_us"] for r in rows if r["parameters"]["cores"] == 1}
    for r in rows:
        t = baselines.get(group(r))
        if t:
            speedup = t / r["metrics"]["time_us"]
            r["metrics"].update(speedup=speedup, efficiency=speedup * 100 / r["parameters"]["cores"])

