"""The course catalogue is shared by the browser, CLI, validator and reports."""
import itertools
import math

FIELDS = {}


def field(key, label, default, *, options=None, bounds=None, group="بار کاری", unit=""):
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
field("cpu", "مدل پردازنده", "timing", group=CPU, options=dict(
    timing="TimingSimpleCPU", minor="MinorCPU", o3="O3CPU"))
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
BINARIES = dict(hello="hello", roi="memory_roi_bench", memory_total="memory_bench",
                threads="parallel_bench", processes="parallel_bench", parallel_roi="parallel_roi_bench")
LESSONS = {}
BASE = ["pattern", "data_kib", "passes", "clock_mhz"]
MEM = BASE + ["cpu", "l1d_kib", "l1i_kib", "l2_kib", "prefetch"]
O3 = BASE + ["iq", "lq", "rob", "issue_width", "commit_width"]
MULTI = ["cores", "data_kib", "passes", "clock_mhz", "l1d_kib", "l2_kib", "banks"]
G_MEM, G_CPU, G_MULTI, G_POWER = "حافظه و کش", "پردازنده و خط لوله", "پردازش موازی", "توان و مساحت"


def lesson(key, group, title, question, fields, metrics, sweep=None, values=(), fixed=None, workload="roi"):
    base = dict(fixed or {})
    params = {name: base.get(name, FIELDS[name]["default"]) for name in fields}
    base.update(params)
    LESSONS[key] = dict(group=group, title=title, question=question, fields=fields,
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
lesson("cpu", G_CPU, "سه مدل پردازنده",
       "با یک برنامه و یک سلسله‌مراتب حافظه، کدام پردازنده حلقه را سریع‌تر تمام می‌کند؟",
       MEM, ["time_us", "ipc", "cpi"], "cpu", ["timing", "minor", "o3"])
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
    lesson(key, G_MULTI, title, "اگر همان تعداد جمع را بین هسته‌ها تقسیم کنیم، شتاب و بازده چقدر می‌شود؟",
           MULTI, ["time_us", "speedup", "efficiency", "dram_bytes"], "cores", [1, 2, 4],
           workload=key)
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

MAX_CASES = 72


def check_value(name, value):
    f = FIELDS[name]
    if type(value) is not type(f["default"]) and not (name == "cell_um2" and type(value) is int):
        raise ValueError(f"{f['label']} — نوع مقدار معتبر نیست")
    if "options" in f and str(value) not in f["options"]:
        raise ValueError(f"{f['label']} — از میان {', '.join(f['options'])} انتخاب کنید")
    if "min" in f and (not f["min"] <= value <= f["max"]):
        raise ValueError(f"{f['label']} — مقدار باید بین {f['min']} و {f['max']} باشد")


def expand(doc):
    if not isinstance(doc, dict) or set(doc) - {"version", "lesson", "parameters", "sweep"}:
        raise ValueError("ساختار JSON آزمایش معتبر نیست")
    key = doc.get("lesson")
    if type(doc.get("version")) is not int or doc["version"] != 1 or not isinstance(key, str) or key not in LESSONS:
        raise ValueError("نسخه یا شناسهٔ مدل آموزشی معتبر نیست")
    model = LESSONS[key]
    params, sweep = doc.get("parameters", {}), doc.get("sweep", {})
    for mapping in (params, sweep):
        if not isinstance(mapping, dict) or set(mapping) - set(model["fields"]):
            raise ValueError("یک پارامتر ناشناخته یا نامربوط به این مدل وارد شده است")
    for name, value in params.items():
        check_value(name, value)
    for name, values in sweep.items():
        if not isinstance(values, list) or not values:
            raise ValueError("برای هر محور مقایسه دست‌کم یک مقدار وارد کنید")
        for value in values:
            check_value(name, value)
        if len(set(values)) != len(values):
            raise ValueError("مقدار تکراری در محور مقایسه وجود دارد")
    if len(sweep) > 3 or math.prod(map(len, sweep.values())) > MAX_CASES:
        raise ValueError("هر آزمایش حداکثر ۳ محور و ۷۲ حالت دارد")
    defaults = {k: v["default"] for k, v in FIELDS.items()}
    base = {**defaults, **model["base"], **params}
    cases = [{**base, **dict(zip(sweep, row))} for row in itertools.product(*sweep.values())]
    for case in cases:
        if key == "cacti":
            case["l1d_kib"] = case["modeled_kib"]
        if key == "parallel_roi":
            case["l2_kib"] = case["shared_kib"]
    normalized = dict(version=1, lesson=key, parameters={k: base[k] for k in model["fields"]}, sweep=sweep)
    return normalized, cases


def value_label(key, value):
    return FIELDS[key].get("options", {}).get(str(value), str(value))

