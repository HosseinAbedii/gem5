"""The course catalogue is shared by the browser, CLI, validator and reports."""
from i18n import LocalizedCatalog, tr
import itertools
import math
import re

FIELDS = {}


def field(key, label, default, *, options=None, bounds=None, group=tr("بار کاری"), unit=""):
    spec = dict(label=label, default=default, group=group, unit=unit)
    if options is not None:
        spec["options"] = options
    else:
        spec["min"], spec["max"] = bounds
    FIELDS[key] = spec


def options(*values):
    return {str(value): str(value) for value in values}


CPU = "پردازنده"
CACHE = "کش و حافظه"
PIPE = "خط لولهٔ O3"
CPU_MODELS = {
    "timing": ("TimingSimpleCPU", "هستهٔ ترتیبی ساده برای پاسخ هر درخواست حافظه صبر می‌کند."),
    "minor": ("MinorCPU", "خط لولهٔ ترتیبی با دو مرحلهٔ واکشی، یک مرحلهٔ رمزگشایی و یک مرحلهٔ اجرا."),
    "o3": ("O3CPU", "صدور خارج از ترتیب و نهایی‌سازی به ترتیب برنامه با صف‌ها و بافر بازترتیب."),
    "atomic": ("AtomicSimpleCPU", "دسترسی اتمی به حافظه و برآورد سادهٔ چرخه‌ها با عرض اجرای قابل تنظیم."),
    "noncaching": ("NonCachingSimpleCPU", "اجرای اتمی با عبور مستقیم از کش‌ها و دسترسی به حافظه."),
}
TIMED_CPUS = ["timing", "minor", "o3"]
field("cpu", "مدل پردازنده", "timing", group=CPU, options={k:v[0] for k,v in CPU_MODELS.items()})
field("atomic_width", "تعداد دستور در هر نوبت اتمی", 1, bounds=(1, 16), group=CPU)
field("clock_mhz", "فرکانس", 1000, bounds=(100, 4000), group=CPU, unit="MHz")
field("data_kib", "اندازهٔ داده", 64, options=options(8, 24, 64), unit="KiB")
field("passes", "تعداد پیمایش", 3, bounds=(1, 32))
field("pattern", "ترتیب دسترسی", "random", options=dict(
    sequential="ترتیبی", strided="گام‌دار", random="تصادفی"))
for key, label, default, values in (
    ("l1i_kib", "ظرفیت کش دستور L1", 32, (8, 16, 32, 64, 128)),
    ("l1d_kib", "ظرفیت کش داده L1", 32, (8, 16, 32, 64, 128)),
    ("l2_kib", "ظرفیت کل کش L2", 256, (64, 128, 256, 512, 1024, 2048)),
):
    field(key, label, default, options=options(*values), group=CACHE, unit="KiB")
field("cache_line_b", "اندازهٔ خط کش", 64, options=options(32,64,128), unit="B", group=CACHE)
field("write_buffers", "بافرهای نوشتن L1D", 8, bounds=(2,64), group=CACHE)
field("l2_assoc", "تعداد راه‌های L2", 16, options=options(2,4,8,16), group=CACHE)
L3 = "کش سطح سوم (L3)"
L3_FIELDS = ["l3_kib", "l3_assoc", "l3_cycles", "l3_mshrs", "l3_replacement"]
field("l3_kib", "ظرفیت کش مشترک L3", 0,
      options={"0":"خاموش", **options(128, 256, 512, 1024, 2048, 4096, 8192)}, group=L3, unit="KiB")
field("l3_assoc", "تعداد راه‌های L3", 16, options=options(4,8,16,32), group=L3)
field("l3_cycles", "تأخیر هر مرحلهٔ L3", 24, bounds=(1,96), group=L3, unit="cycle")
field("l3_mshrs", "ورودی‌های MSHR در L3", 32, bounds=(2,128), group=L3)
field("l3_replacement", "سیاست جایگزینی L3", "lru",
      options={"lru":"LRU","fifo":"FIFO","random":"Random"}, group=L3)
RAM = "حافظهٔ اصلی"
field("dram_type", "نوع DRAM", "ddr3_1600", options={"ddr3_1600":"DDR3-1600","ddr3_2133":"DDR3-2133","ddr4_2400":"DDR4-2400"}, group=RAM)
field("ram_mib", "ظرفیت RAM", 256, options=options(128,256,512,1024), unit="MiB", group=RAM)
field("mem_channels", "تعداد کانال‌های حافظه", 1, options=options(1,2,4), group=RAM)
field("page_policy", "سیاست ردیف DRAM", "open_adaptive", options=options("open","close","open_adaptive","close_adaptive"), group=RAM)
field("assoc", "تعداد راه‌های L1D", 8, options=options(1, 2, 4, 8, 16), group=CACHE)
field("mshrs", "ورودی‌های MSHR در L1D", 16, bounds=(2, 128), group=CACHE)
field("replacement", "جایگزینی در L1D", "lru", options=options("lru", "fifo", "random"), group=CACHE)
field("banks", "بانک‌های L2", 1, options=options(1, 2, 4, 8), group=CACHE)
field("prefetch", "پیش‌واکشی فعال", "id", group=CACHE, options={
    "none": "خاموش", "i": "L1I", "d": "L1D", "l2": "L2",
    "id": "L1I + L1D", "il2": "L1I + L2", "dl2": "L1D + L2",
    "all": "L1I + L1D + L2", "stock": "Stride در هر سه سطح",
    "stride_i": "Stride در L1I", "stride_inst": "Stride در L1I با واکشی دستور"})
field("tag_cycles", "تأخیر برچسب L1D", 1, bounds=(1, 12), group=CACHE, unit="cycle")
field("data_cycles", "تأخیر دادهٔ L1D", 1, bounds=(1, 12), group=CACHE, unit="cycle")
field("access", "دسترسی برچسب و داده", "parallel", group=CACHE, options=dict(
    parallel="هم‌پوشان", sequential="متوالی"))
for key, label, val, lim in (
    ("iq", "ظرفیت صف دستور (IQ)", 64, (8, 512)),
    ("lq", "ظرفیت صف بارگذاری (LQ)", 32, (4, 256)),
    ("rob", "ظرفیت بافر بازترتیب (ROB)", 192, (16, 1024)),
    ("issue_width", "عرض صدور", 8, (1, 16)),
    ("commit_width", "عرض نهایی‌سازی", 8, (1, 16)),
):
    field(key, label, val, bounds=lim, group=PIPE)
field("predictor", "پیش‌بینی انشعاب", "tournament", options=options("local", "tournament", "tage"), group=PIPE)
field("cores", "تعداد هسته‌ها", 1, options=options(1, 2, 4), group=CPU)
field("cell_um2", "مساحت فرضی هر سلول SRAM", 0.5, bounds=(0.001, 100), unit="µm²", group="مدل مساحت")

field("working_kib", "اندازهٔ داده", 24, options=options(8, 24, 64, 256, 512, 1024, 2048), unit="KiB")
field("modeled_kib", "ظرفیت مدل L1D", 32, options=options(16, 32), unit="KiB", group=CACHE)
field("shared_kib", "ظرفیت کش مشترک L2", 256, options=options(32, 256), unit="KiB", group=CACHE)
for key, label in (("fetch_delay", "تأخیر Fetch به Decode"), ("decode_delay", "تأخیر Decode به Execute")):
    field(key, label, 1, bounds=(1, 8), unit="cycle", group="خط لولهٔ Minor")
field("minor_width", "عرض ورودی Decode", 2, bounds=(1, 8), group="خط لولهٔ Minor")
RUBY = "همدوسی و شبکهٔ روی تراشه"
field("line_layout", "محل دادهٔ هسته‌ها", "shared", group=RUBY,
      options={"shared":"یک خط مشترک","private":"یک خط جدا برای هر هسته"})
field("noc_topology", "توپولوژی Garnet", "crossbar", group=RUBY,
      options={"crossbar":"گذرگاه متقاطع (یک مسیریاب)","line":"شبکهٔ خطی"})
field("link_cycles", "تأخیر هر پیوند شبکه", 1, options=options(1,2,4,8), unit="cycle", group=RUBY)
field("coherence_rounds", "تعداد دورهای خواندن و نوشتن", 1, options=options(1,2,4), group=RUBY)

BINARIES = dict(coherence="coherence.riscv", hello="hello", roi="memory_roi_bench", memory_total="memory_bench",
                threads="parallel_bench", processes="parallel_bench", parallel_roi="parallel_roi_bench")
LESSONS = {}
BASE = ["pattern", "data_kib", "passes", "clock_mhz"]
MEM = BASE + ["cpu", "l1d_kib", "l1i_kib", "l2_kib", "prefetch"]
O3 = BASE + ["iq", "lq", "rob", "issue_width", "commit_width"]
MULTI = ["cores", "data_kib", "passes", "clock_mhz", "l1d_kib", "l2_kib", "banks"]
G_MEM, G_CPU, G_MULTI, G_POWER = "حافظه و کش", "پردازنده و خط لوله", "پردازش موازی", "توان و مساحت"


def lesson(key, group, title, question, fields, metrics, sweep=None, values=(), fixed=None, workload="roi"):
    base = dict(fixed or {})
    cpus = TIMED_CPUS if "cpu" in fields or key in ("memory_total", "threads", "processes", "cacti") else [base.get("cpu", "timing")]
    if key in ("cpu", "hello"):
        cpus = list(CPU_MODELS)
    if "cpu" not in fields:
        fields = [*fields, "cpu"]
    if group in (G_MEM, G_CPU) or key in ("processes", "threads"):
        fields = [*fields, *L3_FIELDS]
    params = {name: base.get(name, FIELDS[name]["default"]) for name in fields}
    base.update(params)
    LESSONS[key] = dict(group=group, title=title, question=question, fields=fields, cpus=cpus,
                        metrics=metrics, workload=workload, base=base, template=dict(
                            version=1, lesson=key, parameters=params,
                            sweep={sweep: list(values)} if sweep else {}))


lesson("hello", "راه‌اندازی", "اولین اجرای gem5",
       "یک برنامهٔ RISC-V از شروع تا خروج چند دستور و چند چرخه اجرا می‌کند؟",
       ["clock_mhz"], ["time_us", "instructions", "cycles"], workload="hello")
lesson("cache", G_MEM, "ظرفیت کش داده",
       "برای یک اندازهٔ دادهٔ ثابت، کش بزرگ‌تر چند خطای دسترسی را کم می‌کند؟",
       MEM + ["assoc"], ["time_us", "l1d_misses", "l1d_rate"], "l1d_kib", [16, 32])
lesson("memory_total", G_MEM, "آزمایش پایهٔ حافظه", "ظرفیت L1D چه اثری بر زمان کل راه‌اندازی، مقداردهی و پیمایش آرایه دارد؟",
       ["working_kib", "passes", "l1d_kib", "prefetch", "clock_mhz"], ["time_us", "l1d_misses", "l1d_rate"],
       "l1d_kib", [16, 32], workload="memory_total", fixed={"prefetch":"stock"})
lesson("prefetch", G_MEM, "پیش‌واکشی سخت‌افزاری",
       "آوردن زودتر خط‌های کش چه هزینه‌ای دارد و کدام الگو از آن سود می‌برد؟",
       MEM, ["time_us", "prefetches", "l1d_misses", "l2_misses"],
       "prefetch", ["none", "id", "all"])
lesson("mshr", G_MEM, "کش غیرمسدودکننده و MSHR",
       "کش داده هم‌زمان چند خطای مستقل را می‌تواند دنبال کند؟",
       MEM + ["mshrs"], ["time_us", "mshr_hits", "mshr_misses"], "mshrs", [8, 16, 32],
       fixed={"cpu": "o3"})
lesson("replacement", G_MEM, "سیاست جایگزینی",
       "پس از پر شدن مجموعهٔ کش، انتخاب خط قربانی چه اثری روی زمان دارد؟",
       MEM + ["assoc", "replacement"], ["time_us", "l1d_misses", "l1d_rate"],
       "replacement", ["lru", "fifo", "random"])
lesson("banks", G_MEM, "بانک‌بندی کش L2",
       "با ظرفیت کل ثابت و منابع مستقل هر بانک، زمان دسترسی چگونه تغییر می‌کند؟",
       MEM + ["banks"], ["time_us", "l2_accesses", "l2_misses"], "banks", [1, 2, 4])
lesson("cache_timing", G_MEM, "زمان‌بندی کش",
       "هم‌پوشانی خواندن برچسب و داده چه اثری بر زمان و CPI دارد؟",
       MEM + ["tag_cycles", "data_cycles", "access"], ["time_us", "cpi", "l1d_misses"],
       "access", ["parallel", "sequential"], fixed={"tag_cycles": 2, "data_cycles": 3})
lesson("cache_workshop", G_MEM, "کارگاه سلسله‌مراتب کش",
       "اندازهٔ خط و سازمان کش چه اثری بر خطاهای L1، دسترسی به L2 و زمان حلقه دارند؟",
       MEM + ["cache_line_b","assoc","l2_assoc","write_buffers","replacement","mshrs","banks","tag_cycles","data_cycles","access"],
       ["time_us","l1d_misses","l1d_rate","l2_misses"], "cache_line_b", [32,64,128], fixed={"prefetch":"none"})
lesson("ram", G_MEM, "کارگاه حافظهٔ اصلی",
       "با ثابت ماندن برنامه، نوع DRAM و تعداد کانال‌ها چگونه پهنای باند و تأخیر خواندن را تغییر می‌دهند؟",
       ["cpu","clock_mhz","working_kib","passes","l1d_kib","l2_kib","prefetch","dram_type","ram_mib","mem_channels","page_policy"],
       ["time_us","dram_read_bw","dram_latency_ns","dram_row_hit"], "dram_type", ["ddr3_1600","ddr4_2400"],
       workload="memory_total", fixed={"working_kib":256,"passes":1,"prefetch":"none","l2_kib":64})
lesson("l3", G_MEM, "کارگاه کش سطح سوم (L3)",
       "اگر داده در L2 جا نشود، ظرفیت L3 چه اثری بر برخوردهای کش، ترافیک DRAM و زمان اجرای همان برنامه دارد؟",
       ["cpu","clock_mhz","working_kib","passes","l1i_kib","l1d_kib","l2_kib","l2_assoc","banks",
        "cache_line_b","prefetch","dram_type","ram_mib","mem_channels","page_policy"],
       ["time_us","dram_bytes","l3_hit_rate","l3_hits","l3_misses","l3_accesses","l3_miss_latency_ns"],
       "l3_kib", [0,256,1024], workload="memory_total",
       fixed={"working_kib":512,"passes":3,"l2_kib":64,"prefetch":"none"})
CPU_KNOBS = {**{k:["o3"] for k in ("iq", "lq", "rob", "issue_width", "commit_width", "predictor")},
             **{k:["minor"] for k in ("fetch_delay", "decode_delay", "minor_width")},
             "atomic_width":["atomic", "noncaching"]}
lesson("cpu", G_CPU, "کارگاه مدل‌های پردازنده",
       "یک برنامهٔ ثابت با این مدل‌های اجرای دستور و حافظه چه رفتار متفاوتی دارد؟",
       MEM + list(CPU_KNOBS), ["time_us", "ipc", "cpi"], "cpu", list(CPU_MODELS))
LESSONS["cpu"]["availability"] = {**CPU_KNOBS, **{k:[*TIMED_CPUS, "atomic"] for k in
    ("l1d_kib", "l1i_kib", "l2_kib", "prefetch")}}
lesson("minor_pipeline", G_CPU, "مرحله‌های خط لولهٔ Minor",
       "افزایش فاصلهٔ زمانی بین رمزگشایی و اجرا چه اثری بر IPC و زمان حلقه دارد؟",
       BASE + ["fetch_delay", "decode_delay", "minor_width"], ["time_us", "ipc", "cpi"],
       "decode_delay", [1, 2, 4], fixed={"cpu":"minor"})
for key, title, question, variable, values, evidence, fixed in (
    ("iq", "صف دستور O3", "بزرگ کردن صف دستور چه زمانی گلوگاه صدور را کاهش می‌دهد؟",
     "iq", [32, 64, 128], "iq_full", {}),
    ("lq", "صف بارگذاری O3", "وقتی بارگذاری‌ها منتظر داده هستند، چند ورودی LQ کافی است؟",
     "lq", [16, 32, 64], "lq_full", {"iq": 128}),
    ("rob", "بافر بازترتیب O3", "افزایش ظرفیت ROB چند رخداد پرشدن بافر را حذف می‌کند؟",
     "rob", [96, 192, 384], "rob_full", {"iq": 128, "lq": 64}),
    ("issue", "عرض صدور دستور", "صدور چند دستور در هر چرخه می‌تواند زمان حلقه را کم کند؟",
     "issue_width", [4, 8, 16], "issue_full", {"iq": 128, "lq": 64, "rob": 384}),
    ("commit", "عرض نهایی‌سازی دستور", "اگر O3 بتواند در هر چرخه دستورهای بیشتری نهایی کند، حلقه چقدر زودتر تمام می‌شود؟",
     "commit_width", [4, 8, 16], "commit_full", {"iq": 128, "lq": 64, "rob": 384}),
):
    lesson(key, G_CPU, title, question, O3, ["time_us", "ipc", "cpi", evidence],
           variable, values, fixed={"cpu": "o3", **fixed})
lesson("branch", G_CPU, "پیش‌بینی انشعاب", "پیش‌بین شرطی چه تعداد انشعاب را اشتباه پیش‌بینی می‌کند؟",
       O3 + ["predictor"], ["time_us", "ipc", "branch_misses"], "predictor",
       ["local", "tournament", "tage"], fixed={"cpu": "o3"})
for key, title in (("processes", "چندپردازشی"), ("threads", "چندریسمانی")):
    fields = MULTI + ["l1i_kib", "prefetch", *CPU_KNOBS] if key=="processes" else MULTI
    lesson(key, G_MULTI, title, "اگر همان تعداد جمع را بین هسته‌ها تقسیم کنیم، شتاب و بازده چقدر می‌شود؟",
           fields, ["time_us", "speedup", "efficiency", "dram_bytes"], "cores", [1, 2, 4], workload=key)
LESSONS["processes"]["cpus"] = list(CPU_MODELS)
LESSONS["processes"]["availability"] = {**CPU_KNOBS, **{k:[*TIMED_CPUS, "atomic"] for k in
    ("l1i_kib", "l1d_kib", "l2_kib", "prefetch", "banks")}}
lesson("coherence", G_MULTI, "همدوسی کش با Ruby و Garnet",
       "وقتی هستهٔ صفر می‌نویسد، نسخهٔ همان خط در کش هسته‌های دیگر چه وضعی پیدا می‌کند و شبکه چند بسته جابه‌جا می‌کند؟",
       ["line_layout", "noc_topology", "link_cycles", "cores", "coherence_rounds", "clock_mhz"],
       ["time_us", "noc_packets", "noc_flits", "line_invalidations"], "line_layout", ["shared","private"],
       fixed={"cores":2, "cpu":"timing"}, workload="coherence")
lesson("parallel_roi", G_MULTI, "رقابت هسته‌ها بر سر L2",
       "با شروع هم‌زمان ناحیهٔ اندازه‌گیری، کش مشترک چه اثری بر مقیاس‌پذیری دارد؟",
       ["cores", "shared_kib", "pattern"], ["time_us", "speedup", "efficiency", "l2_misses", "dram_bytes"],
       "cores", [1, 2, 4], fixed={"cpu":"o3", "iq":128, "lq":64, "rob":384}, workload="parallel_roi")
lesson("cacti", G_POWER, "انرژی و مساحت L1D با CACTI",
       "وقتی ظرفیت L1D دو برابر می‌شود، سطح کش و انرژی دسترسی و نشتی چگونه تغییر می‌کند؟",
       BASE + ["modeled_kib"], ["time_us", "cache_nj", "cache_mw", "cache_mm2"],
       "modeled_kib", [16, 32])
lesson("energy", G_POWER, "توان و انرژی DRAM", "عرض نهایی‌سازی چگونه زمان حلقه و انرژی DRAM را تغییر می‌دهد؟",
       O3, ["time_us", "energy_uj", "power_w"], "commit_width", [4, 8, 16],
       fixed={"cpu": "o3", "iq": 128, "lq": 64, "rob": 384})
lesson("area", G_POWER, "مساحت سلول‌های SRAM", "با تغییر ظرفیت کش، آرایهٔ داده چه مساحتی می‌خواهد و زمان حلقه چه تغییری می‌کند؟",
       MEM + ["cell_um2"], ["time_us", "area_mm2", "l1d_misses"], "l1d_kib", [16, 32, 64])

LESSONS["l3"]["cpus"] = list(CPU_MODELS)
LESSONS["l3"]["availability"] = {
    key: [*TIMED_CPUS, "atomic"] for key in ("l1i_kib", "l1d_kib", "l2_kib", "l2_assoc", "banks", "prefetch")
}
for key in ("cpu", "processes", "l3"):
    LESSONS[key]["availability"].update({field:[*TIMED_CPUS, "atomic"] for field in L3_FIELDS})

FIELDS = LocalizedCatalog(FIELDS)
LESSONS = LocalizedCatalog(LESSONS)
CPU_MODELS = LocalizedCatalog(CPU_MODELS)


MAX_CASES = 72


def check_value(name, value):
    f = FIELDS[name]
    if type(value) is not type(f["default"]) and not (name == "cell_um2" and type(value) is int):
        raise ValueError(tr("{0} — نوع مقدار معتبر نیست").format(f['label']))
    if "options" in f and str(value) not in f["options"]:
        raise ValueError(tr("{0} — از میان {1} انتخاب کنید").format(f['label'], ', '.join(f['options'])))
    if "min" in f and (not f["min"] <= value <= f["max"]):
        raise ValueError(tr("{0} — مقدار باید بین {1} و {2} باشد").format(f['label'], f['min'], f['max']))


def expand(doc, library=None):
    from processors import normalize, profile_id
    if not isinstance(doc, dict) or set(doc) - {"version", "lesson", "parameters", "sweep", "processors"}:
        raise ValueError(tr("ساختار JSON آزمایش معتبر نیست"))
    key = doc.get("lesson")
    if type(doc.get("version")) is not int or doc["version"] != 1 or not isinstance(key, str) or key not in LESSONS:
        raise ValueError(tr("نسخه یا شناسهٔ مدل آموزشی معتبر نیست"))
    model = LESSONS[key]
    params, sweep = doc.get("parameters", {}), doc.get("sweep", {})
    for mapping in (params, sweep):
        if not isinstance(mapping, dict) or set(mapping) - set(model["fields"]):
            raise ValueError(tr("یک پارامتر ناشناخته یا نامربوط به این مدل وارد شده است"))
    embedded = doc.get("processors", {})
    if not isinstance(embedded, dict) or len(embedded)>MAX_CASES+1:
        raise ValueError(tr("تعریف‌های پردازنده در JSON معتبر نیستند."))
    profiles = dict(library or {})
    aliases = {}
    for alias, raw in embedded.items():
        if not isinstance(alias, str) or not re.fullmatch(r"user_[A-Za-z0-9_-]{1,64}", alias):
            raise ValueError(tr("شناسهٔ پردازندهٔ سفارشی باید مانند user_narrow نوشته شود."))
        profile = normalize(raw)
        ident = profile_id(profile)
        aliases[alias] = ident
        profiles[ident] = profile
    def resolve(value):
        return aliases.get(value, value) if isinstance(value, str) else value
    if "cpu" in params:
        params = {**params, "cpu":resolve(params["cpu"])}
    if isinstance(sweep.get("cpu"), list):
        sweep = {**sweep, "cpu":[resolve(v) for v in sweep["cpu"]]}

    def validate(name, value):
        if name == "cpu" and isinstance(value, str) and value in profiles:
            if key in ("parallel_roi","coherence") or profiles[value]["family"] not in model["cpus"]:
                raise ValueError(tr("این آزمایش با خانوادهٔ پردازندهٔ انتخابی سازگار نیست."))
        else:
            check_value(name, value)

    for name, value in params.items():
        validate(name, value)
    for name, values in sweep.items():
        if not isinstance(values, list) or not values:
            raise ValueError(tr("برای هر محور مقایسه دست‌کم یک مقدار وارد کنید"))
        for value in values:
            validate(name, value)
        if len(set(values)) != len(values):
            raise ValueError(tr("مقدار تکراری در محور مقایسه وجود دارد"))
    if len(sweep) > 3 or math.prod(map(len, sweep.values())) > MAX_CASES:
        raise ValueError(tr("هر آزمایش حداکثر ۳ محور و ۷۲ حالت دارد"))
    defaults = {k: v["default"] for k, v in FIELDS.items()}
    base = {**defaults, **model["base"], **params}
    selected_ids = sweep.get("cpu", [base["cpu"]])
    def family(ident):
        return profiles[ident]["family"] if ident in profiles else ident
    selected = [family(ident) for ident in selected_ids]
    if any(cpu not in model["cpus"] for cpu in [family(base["cpu"]), *selected]):
        raise ValueError(tr("این آزمایش با مدل پردازندهٔ انتخاب‌شده سازگار نیست."))
    availability = model.get("availability", {})
    for k, compatible in availability.items():
        if k in L3_FIELDS:
            continue  # Validate the effective CPU and L3 capacity for each expanded case below.
        if k in params and not any(cpu in compatible for cpu in selected) and params[k] != model["base"].get(k, FIELDS[k]["default"]):
            raise ValueError(tr("{0} برای پردازندهٔ انتخاب‌شده قابل تنظیم نیست.").format(FIELDS[k]['label']))
        if k in sweep and any(cpu not in compatible for cpu in selected):
            raise ValueError(tr("برای مقایسهٔ {0} یک پردازندهٔ سازگار انتخاب کنید.").format(FIELDS[k]['label']))
    if any(field in sweep for field in L3_FIELDS[1:]) and not any(sweep.get("l3_kib",[base["l3_kib"]])):
        raise ValueError(tr("برای مقایسهٔ تنظیمات داخلی L3، دست‌کم یک ظرفیت روشن انتخاب کنید."))
    cases = []
    for row in itertools.product(*sweep.values()):
        axes = dict(zip(sweep, row))
        ident = axes.get("cpu", base["cpu"])
        profile = profiles.get(ident)
        case = {**base, **(profile["parameters"] if profile else {}), **axes, "cpu": family(ident)}
        if case["cpu"]=="noncaching" and case["l3_kib"]:
            raise ValueError(tr("برای استفاده از L3 یک پردازندهٔ دارای کش انتخاب کنید."))
        if profile:
            case.update(processor_id=ident, processor_name=profile["name"], processor_class=profile["simobject"])
            case.update({"native_"+k:v for k,v in profile["native"].items()})
        cases.append(case)
        if key == "cacti":
            case["l1d_kib"] = case["modeled_kib"]
        if key == "parallel_roi":
            case["l2_kib"] = case["shared_kib"]
    active = [k for k in model["fields"] if k not in availability or any(cpu in availability[k] for cpu in selected)]
    normalized = dict(version=1, lesson=key, parameters={k: base[k] for k in active}, sweep=sweep)
    snapshots = {ident: profiles[ident] for ident in dict.fromkeys([base["cpu"], *selected_ids]) if ident in profiles}
    if snapshots:
        normalized["processors"] = snapshots
    return normalized, cases


def value_label(key, value):
    return FIELDS[key].get("options", {}).get(str(value), str(value))

