"""Map real settings and comparable gem5 measurements onto the same circuit drawing."""
from i18n import language, LocalizedCatalog, tr
from catalog import CPU_MODELS, FIELDS, LESSONS, value_label
from illustration import PARTS, PALETTE, glyph
from functools import lru_cache
from measure import METRICS, measured_core_activity, stats_blocks
from internals import recorded_hardware, recorded_l3, structures

ARCHITECTURE_VERSION = 13

FIELD_MAP = {
    "line_layout": ("ruby", "هر هسته ابتدا یک کلمه می‌خواند. هستهٔ صفر آن را می‌نویسد و هسته‌های دیگر دوباره می‌خوانند. چیدمان آدرس تعیین می‌کند کدام دسترسی‌ها یک خط کش را هدف می‌گیرند.", "line_invalidations"),
    "coherence_rounds": ("ruby", "هر دور همان ترتیب خواندن و نوشتن را تکرار می‌کند و وضعیت کش بین دورها حفظ می‌شود.", "line_invalidations"),
    "noc_topology": ("noc", "در حالت تک‌مسیریاب، تمام کنترلرها به یک مسیریاب وصل‌اند. در شبکهٔ خطی هر کنترلر یک مسیریاب دارد و پیام‌ها از پیوندهای بین آن‌ها عبور می‌کنند.", "noc_latency"),
    "link_cycles": ("noc", "این مقدار، تأخیر هر پیوند داخلی و خارجی Garnet به واحد چرخه است.", "noc_latency"),
    "l3_kib": ("l3", "پس از خطای L2، کش مشترک L3 می‌تواند به درخواست پاسخ دهد. ظرفیت آن تعیین می‌کند چند خط اینجا جا می‌گیرد.", "dram_bytes"),
    "l3_assoc": ("l3", "تعداد راه‌ها مشخص می‌کند چند خط با شاخص یکسان در یک مجموعهٔ L3 جا می‌گیرند.", "l3_hit_rate"),
    "l3_cycles": ("l3", "تأخیر انتخابی جداگانه به برچسب، داده و پاسخ L3 اعمال می‌شود. تأخیر خطای اندازه‌گیری‌شده به مسیر حافظه نیز بستگی دارد.", "time_us"),
    "l3_mshrs": ("l3", "هر ورودی MSHR در L3 وضعیت یک خط با درخواست بی‌پاسخ را پیگیری می‌کند.", "l3_miss_latency_ns"),
    "l3_replacement": ("l3", "هنگام پر بودن یک مجموعه، سیاست جایگزینی خط قربانی را در L3 انتخاب می‌کند.", "l3_misses"),
    "cache_line_b": ("l1d","کش یک خط کامل را جابه‌جا می‌کند. اندازهٔ خط بر استفادهٔ مکانی و ترافیک اثر دارد.","l1d_misses"),
    "l2_assoc": ("l2","تعداد راه‌ها مشخص می‌کند چند خط با شاخص یکسان کنار هم در L2 می‌مانند.","l2_misses"),
    "write_buffers": ("l1d","بافرهای نوشتن، خطوط در انتظار ارسال به سطح بعد را نگه می‌دارند.","time_us"),
    "dram_type": ("dram","نوع DRAM نرخ انتقال و زمان‌بندی بانک‌ها را تعیین می‌کند.","dram_latency_ns"),
    "ram_mib": ("dram","ظرفیت، بازهٔ نشانی حافظه را تعیین می‌کند. با همان دادهٔ کوچک ممکن است زمان ثابت بماند.","time_us"),
    "mem_channels": ("dram","نشانی‌ها بین کنترلرهای مستقل تقسیم می‌شوند. پهنای باند از مجموع بایت‌های واقعی کانال‌ها محاسبه می‌شود.","dram_read_bw"),
    "page_policy": ("dram","سیاست ردیف تعیین می‌کند پس از دسترسی، ردیف بانک باز بماند یا بسته شود.","dram_row_hit"),
    "cpu": ("core", "مدل هسته تعیین می‌کند دستورها چگونه اجرا شوند و هسته چگونه منتظر حافظه بماند.", "ipc"),
    "clock_mhz": ("core", "فرکانس، مدت هر چرخهٔ هسته را تعیین می‌کند.", "time_us"),
    "cores": ("core", "کار بین هسته‌ها تقسیم می‌شود. هر هسته کش خصوصی دارد و به حافظهٔ مشترک وصل است.", "speedup"),
    "atomic_width": ("core", "هستهٔ اتمی در هر نوبت تا این تعداد دستور اجرا می‌کند.", "ipc"),
    "pattern": ("work", "ترتیب نشانی‌ها عوض می‌شود و می‌تواند میزان استفادهٔ دوباره از خطوط کش را تغییر دهد.", "l1d_misses"),
    "passes": ("work", "برنامه این تعداد بار روی داده کار می‌کند.", "instructions"),
    "working_kib": ("work", "این عدد حجم داده‌ای است که برنامهٔ حافظه می‌خواند.", "l1d_misses"),
    "data_kib": ("work", "اندازهٔ داده، تعداد عناصری را تعیین می‌کند که برنامه پردازش می‌کند.", "instructions"),
    "l1i_kib": ("l1i", "کش دستور، خط‌های کد را نزدیک واحد واکشی نگه می‌دارد.", "l1i_misses"),
    "l1d_kib": ("l1d", "ظرفیت کش داده تعیین می‌کند چند بایت نزدیک هسته جا بگیرد. خطای تقاضا درخواست را به سطح بعد می‌فرستد.", "l1d_misses"),
    "assoc": ("l1d", "تعداد راه‌ها مشخص می‌کند در هر مجموعه چند خط هم‌زمان جا می‌گیرد.", "l1d_misses"),
    "mshrs": ("l1d", "ورودی‌های MSHR درخواست‌های بی‌پاسخ کش را نگه می‌دارند. درخواست همان خط می‌تواند با آن‌ها ادغام شود.", "mshr_hits"),
    "replacement": ("l1d", "وقتی همهٔ راه‌های یک مجموعه پر هستند، این سیاست خط قربانی را انتخاب می‌کند.", "l1d_misses"),
    "access": ("l1d", "آرایه‌های برچسب و داده می‌توانند با هم یا یکی پس از دیگری خوانده شوند.", "cpi"),
    "tag_cycles": ("l1d", "جست‌وجوی برچسب برای تشخیص حضور خط، این تعداد چرخه زمان می‌برد.", "cpi"),
    "data_cycles": ("l1d", "خواندن آرایهٔ داده با این تأخیر مدل می‌شود.", "cpi"),
    "prefetch": ("prefetch", "پیش‌واکش برای سطح‌های انتخاب‌شده، پیش از تقاضای بعدی برنامه خط کش می‌خواهد.", "prefetches"),
    "l2_kib": ("l2", "ظرفیت L2 بین بانک‌ها تقسیم می‌شود. خطی که در L1 پیدا نشود می‌تواند در L2 حاضر باشد.", "l2_misses"),
    "banks": ("l2", "بخش‌های مختلف نشانی به بانک‌های مستقل L2 می‌روند. مجموع ظرفیت L2 ثابت می‌ماند.", "l2_accesses"),
    "shared_kib": ("l2", "هسته‌ها از همین ظرفیت مشترک L2 برای مجموعهٔ دادهٔ خود استفاده می‌کنند.", "l2_misses"),
    "iq": ("iq", "دستورها در صف IQ منتظر آماده‌شدن عملوندها و واحد اجرا می‌مانند.", "iq_full"),
    "lq": ("lq", "صف LQ وضعیت بارگذاری‌های در حال اجرا را تا دریافت داده پیگیری می‌کند.", "lq_full"),
    "rob": ("rob", "ROB ترتیب اصلی دستورها را حفظ می‌کند تا نتیجه‌ها به ترتیب برنامه نهایی شوند.", "rob_full"),
    "issue_width": ("issue", "این عرض، سقف دستورهایی است که مرحلهٔ صدور در یک چرخه به واحدهای اجرا می‌فرستد.", "issue_full"),
    "commit_width": ("commit", "این عرض، سقف دستورهایی است که در هر چرخه به ترتیب برنامه نهایی می‌شوند.", "commit_full"),
    "predictor": ("predict", "پیش‌بین، مسیر واکشی بعد از انشعاب را انتخاب می‌کند. مسیر اشتباه بعداً اصلاح می‌شود.", "branch_misses"),
    "fetch_delay": ("decode", "این تأخیر بین خروجی Fetch2 و ورودی Decode قرار دارد.", "ipc"),
    "minor_width": ("decode", "عرض ورودی Decode تعیین می‌کند در هر چرخه چند دستور می‌تواند وارد رمزگشایی شود.", "ipc"),
    "decode_delay": ("execute", "این تأخیر میان خروجی Decode و ورودی Execute قرار دارد.", "ipc"),
    "modeled_kib": ("l1d", "ظرفیت L1D هم در شبیه‌سازی و هم در انتخاب ضرایب انرژی و مساحت CACTI به کار می‌رود.", "cache_nj"),
    "cell_um2": ("sram", "تعداد بیت‌های دادهٔ L1I، L1D و L2 در مساحت هر سلول SRAM ضرب می‌شود.", "area_mm2"),
}

FIELD_MAP = LocalizedCatalog(FIELD_MAP)


def default_field(doc):
    sweep = doc["sweep"]
    varying = next((key for key, values in sweep.items() if len(values) > 1), None)
    if varying:
        return varying
    return next(iter(sweep), next(iter(LESSONS[doc["lesson"]]["template"]["sweep"]), "clock_mhz"))

def topology(lesson, target, p):
    if lesson=="coherence":
        return ["core","ruby","noc","directory","dram"]
    if target=="core" and "processor_id" in p and p["cpu"]=="o3":
        return ["core","fetch","issue","execute","commit"]
    if target=="core" and "processor_id" in p and p["cpu"]=="minor":
        return ["core","fetch1","fetch2","decode","execute"]
    if target in ("decode","execute") and p["cpu"]=="minor": return ["fetch1","fetch2","decode","execute"]
    if target in ("iq","issue"): return ["rename","iq","issue","execute"]
    if lesson=="energy" and target=="commit": return ["rob","commit","dram"]
    if target in ("rob","commit"): return ["rename","rob","commit"]
    if target=="lq": return ["dispatch","lq","l1d","l2"]
    if target=="predict": return ["predict","fetch","decode"]
    if target=="sram" or (lesson=="area" and target in ("l1i","l1d","l2")): return ["l1i","l1d","l2","sram"]
    if lesson=="cacti" and target=="l1d": return ["core","l1d","cacti"]
    if lesson=="hello" or p["cpu"]=="noncaching": return ["work","core","dram"]
    if target=="work": return ["work","core","l1d","l2","dram"]
    if target=="prefetch": return ["prefetch","l1i","l1d","l2"]
    return ["core","l1i","l1d","l2","dram"]

def node_value(key,p,lesson):
    if key=="ruby": return f"{p['cores']} × 32 KiB"
    if key=="noc": return value_label("noc_topology", p["noc_topology"])
    if key=="directory": return "MI_example"
    if key=="core":
        name = {"timing":"Timing","minor":"Minor","o3":"O3","atomic":"Atomic","noncaching":"NonCaching"}[p["cpu"]]
        return f"{p['cores']}× {name}" if p["cores"]>1 else name
    if key=="fetch" and "native_fetchWidth" in p: return str(p["native_fetchWidth"])+" wide"
    if key=="execute" and p["cpu"]=="minor": return str(p["decode_delay"])+" cyc"
    if key=="dram": return f"{p['mem_channels']} ch · {p['ram_mib']} MiB"
    if key=="cacti": return "32 nm"
    if key=="decode" and p["cpu"]!="minor": return ""
    if key=="work" and lesson in ("memory_total","ram","l3","hello","processes","threads"): return "RISC-V ELF"
    keys = {"l1i":"l1i_kib","l1d":"l1d_kib","l2":"l2_kib","l3":"l3_kib","iq":"iq","lq":"lq","rob":"rob",
            "issue":"issue_width","commit":"commit_width","work":"pattern","predict":"predictor",
            "decode":"minor_width","sram":"cell_um2","prefetch":"prefetch"}
    k = keys.get(key)
    return f"{p[k]} {FIELDS[k]['unit']}".strip() if k else ""

def scene(lesson, p, field, actual=None):
    p = {**{k:f["default"] for k,f in FIELDS.items()}, **LESSONS[lesson]["base"], **p, **recorded_l3(actual)}
    target, explanation, metric = FIELD_MAP[field]
    if lesson=="coherence" and field=="cores":
        explanation, metric = tr("هر هسته یک کش یکپارچهٔ خصوصی و یک کنترلر Ruby دارد. هسته‌های بیشتر در هر دور خواندن‌های بیشتری انجام می‌دهند."), "noc_packets"
    keys = topology(lesson,target,p)
    if p["l3_kib"] and "l2" in keys and "dram" in keys:
        keys.insert(keys.index("dram"),"l3")
    width = 724 if "l3" in keys else 574
    branch = keys[:4] in (["core","l1i","l1d","l2"],["prefetch","l1i","l1d","l2"])
    if branch:
        positions = [(12,55),(154,7),(154,104),(304,55),(454,55),(604,55)][:len(keys)]
    else:
        step = (width-24)/len(keys)
        positions = [(round(12+(i+.5)*step-53),55) for i in range(len(keys))]
    if keys[0]=="prefetch":
        levels = {"none":(),"i":(1,),"d":(2,),"l2":(3,),"id":(1,2),"il2":(1,3),"dl2":(2,3),
                  "all":(1,2,3),"stock":(1,2,3),"stride_i":(1,),"stride_inst":(1,)}[p["prefetch"]]
        pairs = [(0,dest) for dest in levels]
    elif keys==["rob","commit","dram"]: pairs = [(0,1)]
    elif branch: pairs = [(0,1),(0,2),(1,3),(2,3), *zip(range(3,len(keys)-1),range(4,len(keys)))]
    elif keys[-1]=="sram": pairs = [(0,3),(1,3),(2,3)]
    else: pairs = list(zip(range(len(keys)-1), range(1,len(keys))))
    edges = []
    for a,b in pairs:
        x,y = positions[a]; xx,yy = positions[b]
        if keys[-1]=="sram" or (keys[0]=="prefetch" and b==3):
            over = 17 + 8*a
            edges.append([[x+53,y],[x+53,over],[xx+53,over],[xx+53,yy]])
        else:
            start,end=x+106,xx; mid=(start+end)/2
            edges.append([[start,y+38],[mid,y+38],[mid,yy+38],[end,yy+38]])
    nodes = []
    for key,(x,y) in zip(keys,positions):
        title,name,kind = PARTS[key]
        if key=="dram": title = value_label("dram_type",p["dram_type"])
        fields = [k for k in LESSONS[lesson]["fields"] if FIELD_MAP[k][0]==key]
        detail = node_value(key,p,lesson)
        if key==target and field!="cpu":
            detail = f"{value_label(field,p[field])} {FIELDS[field]['unit']}".strip()
        nodes.append(dict(key=key,x=x,y=y,title=title,name=name,value=detail,fields=fields,
                          color=PALETTE[kind],glyph=glyph(key,p,field if key==target else None)))
    if target=="l3" and not p["l3_kib"]:
        explanation = (tr("این حالت مرجع L3 ندارد. درخواستِ عبوری از L2 مستقیم به گذرگاه حافظه می‌رود.") if "l2" in keys
                       else tr("در این پیکربندی، هر هسته از مسیر مستقیم به حافظهٔ اصلی وصل است."))
    if field=="cpu":
        explanation = CPU_MODELS[p["cpu"]][1]
    if "processor_name" in p:
        explanation = f"{p['processor_name']} ({p['processor_class']}) · " + explanation
    if lesson=="energy" and field=="commit_width":
        explanation += tr(" انرژی در تراشه‌های DRAM با بازاجرای همین بازه محاسبه می‌شود.")
    if keys[0]=="core" and branch:
        walk = ["core","l1i" if target=="l1i" else "l1d",*keys[3:]]
    elif keys[0]=="prefetch":
        walk = ["prefetch", *[keys[index] for index in levels]]
    elif keys[-1]=="sram":
        walk = [target if target!="sram" else "l1d","sram"]
    else:
        walk = keys
    return dict(internals=structures(lesson, p, actual, field), hardware_source="recorded" if actual else "settings",
                width=width,height=187,target=target,field=field,processor=p.get("processor_id",p["cpu"]),part=PARTS[target][1],explanation=explanation,walk=walk,
                value=p["processor_name"] if field=="cpu" and "processor_name" in p else value_label(field,p[field]),unit="" if field=="l3_kib" and not p[field] else FIELDS[field]["unit"],nodes=nodes,edges=edges,metric=metric)

@lru_cache(maxsize=144)
def archived_core_activity(directory, workload, count):
    if not (directory/"stats.txt").is_file():
        return []
    blocks = stats_blocks(directory)
    if not blocks:
        return []
    return measured_core_activity(blocks[-1] if workload=="parallel_roi" else blocks[0],count)


def measured(result, field=None, case=None, directory=None):
    doc, rows = result["experiment"], result["rows"]
    field = field or default_field(doc)
    if field not in LESSONS[doc["lesson"]]["fields"]:
        raise ValueError(tr("پارامتر در این آزمایش وجود ندارد."))
    axes = list(doc["sweep"])
    def peers(row):
        return [r for r in rows if field in axes and r["settings"].get(field) != row["settings"].get(field)
                and all(r["settings"].get(k) == row["settings"].get(k) for k in axes if k!=field)]
    if case is None:
        row = next(iter(peers(rows[0])), rows[0])
    else:
        row = next((r for r in rows if r["case"]==case), None)
        if row is None: raise ValueError(tr("حالت انتخابی معتبر نیست."))
    other = next(iter(peers(row)), None)
    changes = []
    if field=="cpu" and other and row["parameters"]["cpu"]==other["parameters"]["cpu"] and doc.get("processors"):
        a,b = other["parameters"],row["parameters"]
        from catalog import CPU_KNOBS
        for key in ["clock_mhz", *[k for k,families in CPU_KNOBS.items() if b["cpu"] in families]]:
            if a[key]!=b[key]:
                changes.append((FIELD_MAP[key][0],FIELDS[key]["label"],value_label(key,a[key]),value_label(key,b[key])))
        for key in sorted({k for p in (a,b) for k in p if k.startswith("native_")}):
            if a.get(key)!=b.get(key):
                attr = key.removeprefix("native_")
                part = {"fetchWidth":"fetch","decodeWidth":"decode","renameWidth":"rename",
                        "decodeInputBufferSize":"decode","executeInputBufferSize":"execute"}.get(attr,"core")
                changes.append((part,attr,a.get(key,tr("مقدار کلاس")),b.get(key,tr("مقدار کلاس"))))

    def frame(r):
        folder = directory / f"case-{r['case']:03}" if directory else None
        actual = recorded_hardware(folder) if folder else None
        picture = scene(doc["lesson"],r["parameters"],field,actual)
        if result.get("workload") in ("processes","threads","parallel_roi","coherence"):
            activity = r.get("core_activity")
            if activity is None and folder:
                activity = archived_core_activity(folder,result["workload"],r["parameters"]["cores"])
            if activity:
                picture["internals"]["ruby" if result.get("workload")=="coherence" else "cores"]["activity"] = activity
        readings = {"core":("ipc","IPC"),"l1d":("l1d_misses","miss"),"l1i":("l1i_misses","miss"),
                    "l2":("l2_misses","miss"),"l3":("l3_hits","hit"),"iq":("iq_full","full"),"lq":("lq_full","full"),
                    "rob":("rob_full","full"),"issue":("issue_full","at limit"),"commit":("commit_full","at limit"),
                    "predict":("branch_misses","mispred."),"prefetch":("prefetches","issued"),
                    "cacti":("cache_nj","nJ"),"sram":("area_mm2","mm²"),"dram":("dram_bytes","B")}
        if doc["lesson"]=="coherence": readings.update(ruby=("line_invalidations","inv."), noc=("noc_packets","pkt"))
        if doc["lesson"]=="ram": readings["dram"]=("dram_read_bw","MB/s")
        if doc["lesson"]=="energy": readings["dram"]=("energy_uj","µJ")
        if doc["lesson"]=="cacti": readings["l1d"]=("cache_mm2","mm²")
        for node in picture["nodes"]:
            if any(part==node["key"] for part, *_ in changes):
                node["changed"] = True
            pair = readings.get(node["key"])
            if not pair: continue
            metric, unit = pair
            value = r["metrics"].get(metric)
            if value is None or (r["parameters"]["cpu"] in ("atomic","noncaching") and (unit=="miss" or metric=="dram_bytes")): continue
            number = f"{value:,}" if isinstance(value,int) else f"{value:.3g}"
            node["reading"] = f"{number} {unit}"
            node["measured"] = f"{METRICS[metric][0]} · {number} {METRICS[metric][1]}".strip()
        return dict(case=r["case"],scene=picture)
    primary = "noc_packets" if doc["lesson"]=="coherence" and field=="cores" else FIELD_MAP[field][2]
    lesson_metrics = LESSONS[doc["lesson"]]["metrics"]
    extra = result.get("metric_definitions", {})
    profile_keys = [k for k in extra if k in row["metrics"] or (other and k in other["metrics"])]
    keys = list(dict.fromkeys([primary, *(profile_keys[:1] if field=="cpu" else []), *(["cache_mm2"] if doc["lesson"]=="cacti" else []), *lesson_metrics, "time_us"]))
    evidence = []
    for k in keys:
        v = row["metrics"].get(k); old = other["metrics"].get(k) if other else None
        if v is None and old is None and k not in extra: continue
        label, unit = extra[k] if k in extra else METRICS[k]
        evidence.append(dict(key=k,label=label,unit=unit,value=v,before=old))
        if len(evidence)==3: break
    messages = {
        "iq_full":tr("بار مرحلهٔ تغییر نام با صف دستور پُر روبه‌رو شد."),
        "lq_full":tr("بار مرحلهٔ تغییر نام با صف بارگذاری پُر روبه‌رو شد."),
        "rob_full":tr("بار مرحلهٔ تغییر نام با بافر بازترتیب پُر روبه‌رو شد."),
        "branch_misses":tr("انشعاب با پیش‌بینی اشتباه در نهایی‌سازی ثبت شد."),
        "l1d_misses":tr("درخواست تقاضا داده را در L1D پیدا نکرد."),
        "l1i_misses":tr("درخواست واکشی دستور در L1I خطا داشت."),
        "l2_misses":tr("درخواست تقاضا در L2 خطا داشت."),
        "issue_full":tr("نمونه در سقف عرض صدور ثبت شد."),
        "commit_full":tr("نمونه در سقف عرض نهایی‌سازی ثبت شد."),
    }
    value = row["metrics"].get(primary)
    finding = ""
    if primary in messages and value is not None:
        count = f"{value:,}".translate(str.maketrans("0123456789,","۰۱۲۳۴۵۶۷۸۹٬") if language()=="fa" else {})
        finding = (tr("در حالت انتخابی، {0} {1}").format(count, messages[primary]) if value else
                   tr("در حالت انتخابی، شمارندهٔ «{0}» صفر ثبت شد.").format(METRICS[primary][0]))
    if doc["lesson"]=="cpu" and any(r and r["parameters"]["cpu"] in ("atomic","noncaching") for r in (row,other)):
        finding = tr("مدل اتمی چرخه‌ها را با تقریب ساده حساب می‌کند. این مقایسه رفتار مدل‌های شبیه‌سازی را نشان می‌دهد.")
    if changes:
        detail = (", " if language()=="en" else "، ").join(tr("{0} از {1} به {2}").format(label, before, after) for _,label,before,after in changes[:3])
        finding = tr("تفاوت تنظیمات دو پردازنده در این اجرا: ") + detail + "." + (" " + finding if finding else "")
    return dict(field=field,selected=frame(row),reference=frame(other) if other else None,evidence=evidence,finding=finding)
