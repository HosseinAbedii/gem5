"""Read the correct interval and validate that the guest finished its work."""
from i18n import LocalizedCatalog, tr
import configparser
import json
import math
import subprocess
import re
import sys
from pathlib import Path

from processors import measure_counters

ROOT = Path(__file__).resolve().parent
COURSE_TOOLS = ROOT / "course" if (ROOT / "course").is_dir() else ROOT.parent / "scripts"
sys.path.insert(0, str(COURSE_TOOLS))
from run_phase05_dram_energy import DRAM, rank_energy, stats_blocks

METRICS = {
    "watched_access_ns": ("میانگین زمان دسترسی به دادهٔ زیر نظر", "ns"),
    "noc_hops": ("میانگین پرش شبکه برای هر فلیت دریافتی", ""),
    "noc_packets": ("بسته‌های تزریق‌شده در Garnet", ""),
    "noc_flits": ("فلیت‌های تزریق‌شده در Garnet", ""),
    "noc_latency": ("تأخیر میانگین بستهٔ دریافت‌شده", "ns"),
    "line_invalidations": ("بی‌اعتبارسازی خطوط دادهٔ آزمایش", ""),
    "l3_accesses": ("دسترسی‌های تقاضا به L3", ""),
    "l3_hits": ("برخوردهای تقاضا در L3", ""),
    "l3_misses": ("خطاهای تقاضا در L3", ""),
    "l3_hit_rate": ("نرخ برخورد تقاضا در L3", "%"),
    "l3_miss_latency_ns": ("تأخیر میانگین خطای تقاضا در L3", "ns"),
    "dram_read_bw": ("پهنای باند خواندن DRAM", "MB/s"), "dram_latency_ns": ("تأخیر میانگین خواندن DRAM", "ns"),
    "dram_row_hit": ("نرخ برخورد ردیف در خواندن", "%"), "dram_reads": ("برست‌های خواندن DRAM", ""),
    "dram_writes": ("برست‌های نوشتن DRAM", ""), "dram_read_bytes": ("بایت‌های خوانده‌شده از DRAM", "B"),
    "dram_write_bytes": ("بایت‌های نوشته‌شده در DRAM", "B"),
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


METRICS = LocalizedCatalog(METRICS)


def validate_guest(directory, case):
    work, p = case["workload"], case["parameters"]
    log = (directory / "run.log").read_text(errors="replace")
    if work == "parallel_roi":
        verifier = COURSE_TOOLS / "verify_phase04_run.py"
        check = subprocess.run([sys.executable, str(verifier), "--outdir", str(directory), "--cores",
                                str(p["cores"]), "--pattern", p["pattern"]], capture_output=True, text=True)
        if check.returncode:
            raise ValueError(check.stderr.strip() or tr("حاصل محاسبهٔ یکی از هسته‌ها تأیید نشد"))
        return
    if "processor" in case:
        expected = ",".join([case["processor"]["simobject"]]*p["cores"])
        if "LAB_PROCESSOR_CLASS "+expected not in log.splitlines():
            raise ValueError(tr("کلاس ساخته‌شدهٔ هسته‌ها با تعریف پردازنده هم‌خوان نیست."))
    if not re.search(r"^LAB_EXIT code=0 tick=\d+ cause=exiting with last active thread context$", log, re.M):
        raise ValueError(tr("خروج موفق برنامهٔ مهمان تأیید نشد"))
    if work == "coherence":
        for rank in range(p["cores"]):
            if (directory / f"worker-{rank}.txt").read_text().strip() != "COHERENCE_OK":
                raise ValueError(tr("مقدار دادهٔ خوانده‌شده در هستهٔ {0} تأیید نشد.").format(rank))
        return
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
                raise ValueError(tr("خروجی پردازهٔ {0} با سهم دادهٔ آن هم‌خوان نیست").format(i))
        good = True
    if not good:
        raise ValueError(tr("حاصل محاسبه یا تعداد دسترسی‌های برنامه با ورودی آزمایش هم‌خوان نیست"))


def configuration(directory):
    cfg = configparser.ConfigParser(interpolation=None)
    cfg.optionxform = str
    with (directory / "config.ini").open() as f:
        cfg.read_file(f)
    return cfg


def _stat_int(stats, key):
    if key not in stats:
        return None
    try:
        return int(stats[key])
    except (TypeError, ValueError, OverflowError):
        return None


def _stat_float(stats, key):
    if key not in stats:
        return None
    try:
        value = float(stats[key])
    except (TypeError, ValueError, OverflowError):
        return None
    return value if math.isfinite(value) else None


def measured_core_activity(stats, count):
    """Return measured per-core cycles, committed instructions, and IPC.

    gem5 uses an unindexed core path for a one-core board and zero-based
    coresN paths for multi-core boards. Missing or invalid counters stay
    None. simInsts is used only for one core, where it cannot be
    duplicated across cores.
    """
    if isinstance(count, bool) or not isinstance(count, int) or count < 1:
        raise ValueError("count must be a positive integer")

    activity = []
    for index in range(count):
        prefix = ("board.processor.cores.core" if count == 1
                  else f"board.processor.cores{index}.core")
        cycles = _stat_int(stats, prefix + ".numCycles")

        instructions = None
        has_per_core_counter = False
        for suffix in ("commitStats0.numInsts", "committedInsts", "thread_0.numInsts"):
            key = prefix + "." + suffix
            if key in stats:
                instructions = _stat_int(stats, key)
                has_per_core_counter = True
                break
        if not has_per_core_counter and count == 1:
            instructions = _stat_int(stats, "simInsts")

        ipc = (float(instructions / cycles)
               if instructions is not None and cycles not in (None, 0) else None)
        if ipc is None:
            ipc = _stat_float(stats, prefix + ".ipc")
        activity.append({"core": index, "cycles": cycles,
                         "instructions": instructions, "ipc": ipc})
    return activity


def l3_metrics(cfg, stats, p, tick_frequency):
    """Check the instantiated cache and every L2 port before attributing measurements to L3."""
    prefix = "board.cache_hierarchy."
    name = prefix+"l3cache"
    size = p.get("l3_kib",0)
    if not size and name not in cfg:
        return {}
    if not size or name not in cfg:
        raise ValueError(tr("وجود کش L3 در config.ini با حالت انتخاب‌شده یکسان نیست."))
    cache = cfg[name]
    cycles = p["l3_cycles"]
    expected = {"size":size*1024, "assoc":p["l3_assoc"], "mshrs":p["l3_mshrs"],
                "tag_latency":cycles, "data_latency":cycles, "response_latency":cycles}
    policy = {"lru":"LRURP", "fifo":"FIFORP", "random":"RandomRP"}[p["l3_replacement"]]
    if (cache.get("type")!="Cache" or any(cache.get(key)!=str(value) for key,value in expected.items())
            or cfg.get(cache.get("replacement_policy",""),"type",fallback="")!=policy):
        raise ValueError(tr("هندسه، زمان‌بندی یا سیاست L3 با config.ini هم‌خوان نیست."))
    banks = [cfg[s] for s in cfg if re.fullmatch(r"board\.cache_hierarchy\.(?:l2cache|extra_l2\d*)",s)]
    def peer(port):
        return port.partition("[")[0]
    if (len(banks)!=p["banks"] or any(peer(bank["mem_side"])!=prefix+"l3bus.cpu_side_ports" for bank in banks)
            or peer(cache["cpu_side"])!=prefix+"l3bus.mem_side_ports"
            or peer(cache["mem_side"])!=prefix+"membus.cpu_side_ports"):
        raise ValueError(tr("اتصال بانک‌های L2 به L3 و گذرگاه حافظه در config.ini تأیید نشد."))
    if p["cpu"]=="atomic":
        return {}
    # gem5 suppresses zero entries in these demand-count vectors.
    hits = int(stats.get(name+".demandHits::total",0))
    misses = int(stats.get(name+".demandMisses::total",0))
    accesses = int(stats.get(name+".demandAccesses::total",0))
    if hits + misses != accesses:
        raise ValueError(tr("مجموع برخوردها و خطاهای L3 با تعداد دسترسی‌های تقاضا برابر نیست."))
    ticks = stats.get(name+".demandMissLatency::total")
    return dict(l3_accesses=accesses, l3_hits=hits, l3_misses=misses,
                l3_hit_rate=100*hits/accesses if accesses else None,
                l3_miss_latency_ns=float(ticks)*1e9/tick_frequency/misses if misses and ticks is not None else None)


def read_case(directory, case):
    validate_guest(directory, case)
    work, p = case["workload"], case["parameters"]
    blocks = stats_blocks(directory)
    allowed = (1, 2) if work == "parallel_roi" else (2,) if work == "roi" else (1,)
    if len(blocks) not in allowed:
        raise ValueError(tr("تعداد بازه‌های آمار با برنامهٔ انتخابی هم‌خوان نیست"))
    s = blocks[-1] if work == "parallel_roi" else blocks[0]
    cfg = configuration(directory)
    cores = [k for k in cfg if re.fullmatch(r"board\.processor\.cores\d*\.core", k)]
    if len(cores) != p["cores"]:
        raise ValueError(tr("تعداد هسته‌ها با config.ini هم‌خوان نیست"))
    types = dict(timing="BaseTimingSimpleCPU", minor="BaseMinorCPU", o3="BaseO3CPU",
                 atomic="BaseAtomicSimpleCPU", noncaching="BaseNonCachingSimpleCPU")
    profile = case.get("processor")
    expected_type = profile["config_type"] if profile else types[p["cpu"]]
    if any(cfg[k]["type"] != expected_type for k in cores):
        raise ValueError(tr("نوع هستهٔ اجراشده با انتخاب آزمایش یکسان نیست."))
    if p["cpu"] in ("atomic","noncaching"):
        mem_mode = "atomic_noncaching" if p["cpu"]=="noncaching" else "atomic"
        if cfg["board"]["mem_mode"] != mem_mode or any(int(cfg[k]["width"]) != p["atomic_width"] for k in cores):
            raise ValueError(tr("عرض هسته یا روش دسترسی حافظه با مدل اتمی انتخاب‌شده یکسان نیست."))
    if profile and any(int(cfg[k][attr]) != v for k in cores for attr, v in profile["native"].items()):
        raise ValueError(tr("پارامترهای اختصاصی کلاس با config.ini هم‌خوان نیست."))
    if p["cpu"]=="minor" and (profile or case["lesson"] in ("minor_pipeline","cpu","processes")):
        fields = {"fetch2ToDecodeForwardDelay":"fetch_delay","decodeToExecuteForwardDelay":"decode_delay","decodeInputWidth":"minor_width"}
        if any(int(cfg[k][setting]) != p[field] for k in cores for setting,field in fields.items()):
            raise ValueError(tr("مراحل Minor با پارامترهای درخواستی یکسان نیستند."))
    cycles = sum(int(s[k + ".numCycles"]) for k in cores)
    inst, ticks, freq = (int(s[k]) for k in ("simInsts", "simTicks", "simFreq"))
    if min(inst, ticks, freq, cycles) <= 0:
        raise ValueError(tr("بازهٔ آماری خالی است"))
    metrics = dict(time_us=ticks * 1e6 / freq, cycles=cycles, instructions=inst,
                   ipc=inst / cycles, cpi=cycles / inst)
    metrics.update(l3_metrics(cfg,s,p,freq))
    if len(cores) == 1:
        for key in ("ipc", "cpi"):
            if cores[0] + "." + key in s:
                metrics[key] = float(s[cores[0] + "." + key])
    if profile:
        metrics.update(measure_counters(profile, s, min(cores)))
    ctrl = "board.memory.mem_ctrl."
    if p["cpu"] not in ("atomic","noncaching") and ctrl+"bytesReadSys" in s and ctrl+"bytesWrittenSys" in s:
        metrics["dram_bytes"] = int(s[ctrl+"bytesReadSys"]) + int(s[ctrl+"bytesWrittenSys"])
    if work=="coherence":
        from coherence import network_metrics
        metrics.update(network_metrics(cfg, s, p))
        return metrics, s
    if case["lesson"] in ("ram", "cache_workshop", "l3"):
        ctrl_names = [k for k in cfg if re.fullmatch(r"board\.memory\.mem_ctrl\d*", k)]
        ranges = cfg["board"]["mem_ranges"].split(":")
        if (len(ctrl_names)!=p["mem_channels"] or len(ranges)!=2 or int(ranges[1])-int(ranges[0])!=p["ram_mib"]*2**20
                or int(cfg["board"]["cache_line_size"])!=p["cache_line_b"]):
            raise ValueError(tr("هندسهٔ حافظهٔ اجراشده با تنظیمات آزمایش هم‌خوان نیست."))
        rate = {"ddr3_1600":1600,"ddr3_2133":2133,"ddr4_2400":2400}[p["dram_type"]]
        for ctrl_name in ctrl_names:
            dram = cfg[ctrl_name+".dram"]
            if abs(int(dram["tCK"])-freq*2e-6/rate)>1.1 or dram["page_policy"]!=p["page_policy"]:
                raise ValueError(tr("زمان‌بندی یا سیاست ردیف DRAM با پیکربندی انتخابی یکسان نیست."))
        if p["cpu"] not in ("atomic","noncaching"):
            def dram_sum(name):
                return sum(int(s[ctrl_name+".dram."+name]) for ctrl_name in ctrl_names)
            reads, writes = dram_sum("readBursts"), dram_sum("writeBursts")
            rd_bytes, wr_bytes = dram_sum("dramBytesRead"), dram_sum("dramBytesWritten")
            metrics.update(dram_reads=reads, dram_writes=writes, dram_read_bytes=rd_bytes, dram_write_bytes=wr_bytes,
                           dram_read_bw=rd_bytes*freq/ticks/1e6,
                           dram_latency_ns=dram_sum("totMemAccLat")*1e9/freq/reads if reads else None,
                           dram_row_hit=100*dram_sum("readRowHits")/reads if reads else None,
                           dram_bytes=sum(int(s[k+"."+stat]) for k in ctrl_names for stat in ("bytesReadSys","bytesWrittenSys")))
    if work == "parallel_roi":
        metrics["dram_bytes"] = int(s.get(DRAM+".dramBytesRead", 0)) + int(s.get(DRAM+".dramBytesWritten", 0))
    if work == "hello" or p["cpu"] == "noncaching":
        return metrics, s
    caches = [k for k in cfg if cfg[k].get("type") == "Cache"]
    l1d = [k for k in caches if ".l1dcaches" in k]
    l1i = [k for k in caches if ".l1icaches" in k]
    l2 = [k for k in caches if ".l2cache" in k or ".extra_l2" in k]
    if len(l1d) != p["cores"] or len(l2) != p["banks"]:
        raise ValueError(tr("تعداد کش‌ها با config.ini هم‌خوان نیست"))
    if any(int(cfg[k]["size"]) != p["l1d_kib"] * 1024 for k in l1d) or sum(
        int(cfg[k]["size"]) for k in l2) != p["l2_kib"] * 1024:
        raise ValueError(tr("ظرفیت کش با config.ini هم‌خوان نیست"))

    if case["lesson"]=="cache_workshop" and (any(int(cfg[k]["write_buffers"])!=p["write_buffers"] for k in l1d)
            or any(int(cfg[k]["assoc"])!=p["l2_assoc"] for k in l2)):
        raise ValueError(tr("راه‌های L2 یا بافرهای نوشتن L1D با پیکربندی یکسان نیستند."))
    if p["cpu"]=="atomic":
        # The timed cache/DRAM demand counters are not comparable for atomic accesses.
        return metrics, s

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
            raise ValueError(tr("تنظیمات O3 با config.ini هم‌خوان نیست"))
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
            raise ValueError(tr("هندسهٔ کش با مدل CACTI هم‌خوان نیست"))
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
        raise ValueError(tr("بازهٔ انرژی با اجرای مرجع یکسان نیست"))
    if (path/"config.ini").read_bytes() != (path.parent/"config.ini").read_bytes():
        raise ValueError(tr("تنظیمات در بازاجرای انرژی تغییر کرده‌اند"))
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

