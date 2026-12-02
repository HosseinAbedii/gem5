"""Schematic views of the configured CPU, cache sets and DRAM organization."""
from functools import lru_cache
import re

from catalog import CPU_MODELS, FIELDS, value_label
from i18n import tr
from measure import configuration

INK, LINE, MUTED = "#f3fcff", "#76a6aa", "#bed9de"
TEAL, AMBER, BLUE = "#83e3c5", "#ffcc7b", "#a4caff"


class Diagram:
    def __init__(self, title, explanation):
        self.data = dict(title=title, explanation=explanation, width=590, height=164,
                         marks=[], facts=[], metrics=[])
        self.marks = self.data["marks"]

    def rect(self, x, y, w, h, fill, radius=4):
        self.marks.append(["rect", x, y, w, h, fill, radius])

    def label(self, x, y, text, size=13, color=INK):
        self.marks.append(["text", x, y, str(text), size, color])

    def wire(self, *points):
        self.marks.append(["line", list(points), LINE])

    def box(self, x, y, w, title, detail="", color=TEAL):
        self.rect(x, y, w, 52, color, 7)
        self.rect(x+1.6, y+1.6, w-3.2, 48.8, "#1a3844", 6)
        self.label(x+w/2, y+(22 if detail else 31), title, 14)
        if detail:
            self.label(x+w/2, y+40, detail, 12, color)

    def fact(self, label, value):
        self.data["facts"].append([label, str(value)])


@lru_cache(maxsize=160)
def recorded_hardware(directory):
    """Run directories are immutable once complete. Only read their instantiated components."""
    if not (directory/"config.ini").is_file():
        return {}
    cfg = configuration(directory)
    cache_sections = {level: [cfg[s] for s in cfg if re.fullmatch(pattern, s)]
                      for level, pattern in {
                          "l1i":r"board\.cache_hierarchy\.l1icaches\d*",
                          "l1d":r"board\.cache_hierarchy\.l1dcaches\d*",
                          "l2":r"board\.cache_hierarchy\.(?:l2cache|extra_l2\d*)",
                          "l3":r"board\.cache_hierarchy\.l3cache",
                      }.items()}
    cache = {k: (sum(int(v["size"]) for v in levels) if k=="l2" else int(levels[0]["size"]),
                 int(levels[0]["assoc"]), len(levels) if k=="l2" else 1)
             for k,levels in cache_sections.items() if levels}
    drams = [cfg[s] for s in cfg if re.fullmatch(r"board\.memory\.mem_ctrl\d*\.dram",s)]
    cores = [s for s in cfg if re.fullmatch(r"board\.processor\.cores\d*\.core", s)]
    data = {"cache":cache, "line":int(cfg["board"]["cache_line_size"])}
    if cache_sections["l3"]:
        level = cache_sections["l3"][0]
        data["l3_settings"] = {key:int(level[attr]) for key,attr in
                               (("l3_cycles","tag_latency"),("l3_mshrs","mshrs")) if attr in level}
        policy = cfg.get(level.get("replacement_policy",""),"type",fallback="")
        if policy:
            data["l3_settings"]["l3_replacement"] = {"LRURP":"lru","FIFORP":"fifo","RandomRP":"random"}.get(policy,policy)
    if drams:
        dram = drams[0]
        data["dram"] = dict(channels=len(drams), ranks=int(dram["ranks_per_channel"]),
                            banks=int(dram["banks_per_rank"]), groups=int(dram["bank_groups_per_rank"]),
                            policy=dram["page_policy"])
    if cores:
        data["core_count"] = len(cores)
        core = cfg[cores[0]]
        attrs = {"native_fetchWidth":"fetchWidth", "native_decodeWidth":"decodeWidth",
                 "native_renameWidth":"renameWidth", "issue_width":"issueWidth", "commit_width":"commitWidth",
                 "rob":"numROBEntries", "lq":"LQEntries", "minor_width":"decodeInputWidth",
                 "fetch_delay":"fetch2ToDecodeForwardDelay", "decode_delay":"decodeToExecuteForwardDelay",
                 "atomic_width":"width"}
        data["cpu"] = {key:int(core[attr]) for key,attr in attrs.items() if attr in core}
        iq = next((s for s in cfg if re.fullmatch(re.escape(cores[0])+r"\.instQueues\d*",s)),None)
        if iq:
            data["cpu"]["iq"] = int(cfg[iq]["numEntries"])
    return data


def cpu_diagram(p, cache_attached):
    family = p["cpu"]
    model, explanation = CPU_MODELS[family]
    d = Diagram(p.get("processor_name",model), explanation)
    d.fact(tr("کلاس هسته"), p.get("processor_class","Riscv"+model))
    d.fact(FIELDS["clock_mhz"]["label"], str(p["clock_mhz"])+" MHz")
    d.fact(FIELDS["cores"]["label"], p["cores"])
    d.data["metrics"] = ["ipc","cycles","instructions"]
    if family == "o3":
        widths = [(str(p["native_"+k+"Width"])+" / cyc") if "native_"+k+"Width" in p else "" for k in ("fetch","decode","rename")]
        for x in (100,208,316,456):
            d.wire((x,49),(x+18,49))
        for x,name,value in zip((10,118,226),("Fetch","Decode","Rename"),widths):
            d.box(x,23,90,name,value)
        d.box(334,23,122,"IEW",str(p["issue_width"])+" / cyc",AMBER)
        d.box(474,23,106,"Commit",str(p["commit_width"])+" / cyc")
        d.wire((271,75),(271,90),(187,90),(187,103))
        d.wire((395,75),(395,103)); d.wire((527,75),(527,103))
        for x,w,name,key in [(116,142,"IQ","iq"),(320,149,"LQ","lq"),(475,104,"ROB","rob")]:
            d.box(x,103,w,name,str(p[key]),BLUE)
        d.data["metrics"] = ["ipc","iq_full","rob_full"]
    elif family == "minor":
        for i,(name,detail) in enumerate([("Fetch1","I-cache"),("Fetch2","FIFO"),("Decode",str(p["minor_width"])+" wide"),("Execute","FU / LSQ")]):
            x=12+i*145
            if i: d.wire((x-25,76),(x,76))
            d.box(x,50,120,name,detail,AMBER if i==2 else TEAL)
        d.label(288,133,"Fetch2 → Decode    "+str(p["fetch_delay"])+" cyc",13,MUTED)
        d.fact(FIELDS["decode_delay"]["label"],str(p["decode_delay"])+" cyc")
    elif family == "timing":
        for left,right in [(146,217),(364,435)]: d.wire((left,62),(right,62))
        d.box(12,36,134,"Fetch","I-port"); d.box(217,36,147,"Execute","in-order",AMBER)
        d.box(435,36,143,"Timing port","request",BLUE)
        d.wire((506,88),(506,124),(291,124),(291,88))
        d.label(398,148,tr("پاسخ حافظه"),13,MUTED)
    else:
        direct = not cache_attached
        d.wire((157,77),(220,77)); d.wire((373,77),(435,77))
        d.box(12,51,145,"Atomic core",str(p["atomic_width"])+" / tick",AMBER)
        d.box(220,51,153,"Atomic port","read / write")
        d.box(435,51,143,"Memory" if direct else ("L1 → L2 → L3" if p.get("l3_kib") else "L1 → L2"),"direct" if direct else "cache path",BLUE)
        d.label(295,138,tr("مسیر مستقیم به حافظه") if direct else tr("درخواست اتمی از مسیر کش عبور می‌کند"),14,MUTED)
    return d.data


def recorded_l3(actual):
    if not actual or "cache" not in actual:
        return {}
    geometry = actual["cache"].get("l3")
    if geometry is None:
        return {"l3_kib":0}
    size, ways, _ = geometry
    return {"l3_kib":size//1024, "l3_assoc":ways, **actual.get("l3_settings",{})}


def cache_diagram(level, p, actual, attached, field=None):
    level_name = level.upper()
    if not attached:
        d=Diagram(level_name,tr("در این پیکربندی، هسته مستقیماً به حافظه وصل است. کشی در این مسیر ساخته نمی‌شود."))
        d.wire((180,81),(400,81)); d.box(27,55,153,"CPU"); d.box(400,55,160,"DRAM",color=BLUE)
        return d.data
    if level=="l3" and not p["l3_kib"]:
        d=Diagram(tr("L3 خاموش است"),
                  tr("در این حالت، درخواست عبوری از L2 مستقیم به گذرگاه حافظه می‌رسد. ستون‌های آمار L3 برای این حالت خالی‌اند."))
        d.box(25,55,147,"L2",str(p["l2_kib"])+" KiB",TEAL)
        d.wire((172,81),(400,81));d.label(285,67,tr("گذرگاه حافظه"),13,MUTED)
        d.box(400,55,160,"DRAM",str(p["ram_mib"])+" MiB",BLUE)
        d.data["metrics"]=["dram_bytes","time_us"]
        return d.data
    capacity=p[level+"_kib"]*1024
    ways={"l1i":8,"l1d":p["assoc"],"l2":p["l2_assoc"],"l3":p["l3_assoc"]}[level]
    banks=p["banks"] if level=="l2" else 1
    capacity,ways,banks=actual.get("cache",{}).get(level,(capacity,ways,banks))
    line=actual.get("line",p["cache_line_b"])
    sets=capacity//(banks*ways*line)
    d=Diagram(level_name,tr("شاخص نشانی یک مجموعه را انتخاب می‌کند. برچسب در راه‌های آن مجموعه بررسی می‌شود و هر خانه یک خط کش است."))
    d.fact(tr("ظرفیت کش"),str(capacity//1024)+" KiB")
    d.fact(tr("مجموعه در هر بانک"),sets); d.fact(tr("راه در هر مجموعه"),ways)
    d.fact(FIELDS["cache_line_b"]["label"],str(line)+" B")
    if level=="l3":
        d.data["explanation"]=tr("همهٔ هسته‌ها و بانک‌های L2 از این کش استفاده می‌کنند. شاخص نشانی یک مجموعه را انتخاب می‌کند. اگر خط در راه‌های آن مجموعه پیدا شود، L3 به درخواست پاسخ می‌دهد.")
        for key in ("l3_cycles","l3_mshrs","l3_replacement"):
            unit=FIELDS[key]["unit"]
            d.fact(FIELDS[key]["label"],value_label(key,p[key])+(" "+unit if unit else ""))
    if level=="l1d":
        d.fact(FIELDS["mshrs"]["label"],p["mshrs"])
        d.fact(FIELDS["write_buffers"]["label"],p["write_buffers"])
        d.fact(FIELDS["replacement"]["label"],value_label("replacement",p["replacement"]))
    if level=="l2": d.fact(FIELDS["banks"]["label"],banks)
    d.data["metrics"]={"l1d":["l1d_misses","l1d_rate"],"l1i":["l1i_misses"],"l2":["l2_accesses","l2_misses"],
                       "l3":["l3_hits","l3_misses","l3_hit_rate"]}[level]
    if level=="l1d" and field in ("mshrs","write_buffers"):
        queue = "MSHR" if field=="mshrs" else "Write buffer"
        count=p[field]
        d.box(12,53,128,"L1D",queue)
        d.wire((140,79),(180,79));d.rect(180,43,242,73,"#294854")
        d.label(301,65,queue+" × "+str(count),14)
        shown=min(8,count)
        for i in range(shown):
            d.rect(194+i*24,78,20,20,"#7abdb5",3)
        if count>shown:
            d.label(402,94,"…",15,TEAL)
        d.wire((422,79),(463,79));d.box(463,53,112,"L2","request",BLUE)
        d.data["metrics"]=["mshr_hits","mshr_misses","l1d_misses"] if field=="mshrs" else ["l1d_misses","time_us"]
        return d.data
    if level=="l1d" and field in ("access","tag_cycles","data_cycles"):
        d.box(12,54,104,"Address","L1D")
        sequential=p["access"]=="sequential"
        if sequential:
            for a,b in [(116,180),(305,385)]:
                d.wire((a,80),(b,80))
            d.box(180,54,125,"Tag",str(p["tag_cycles"])+" cyc",TEAL)
            d.box(385,54,125,"Data",str(p["data_cycles"])+" cyc",AMBER)
        else:
            d.wire((116,80),(159,80),(159,43),(208,43))
            d.wire((159,80),(159,119),(208,119))
            d.box(208,17,125,"Tag",str(p["tag_cycles"])+" cyc")
            d.box(208,93,125,"Data",str(p["data_cycles"])+" cyc",AMBER)
            d.wire((333,43),(376,43),(376,80),(438,80))
            d.wire((333,119),(376,119),(376,80))
            d.box(438,54,135,"Response",color=BLUE)
        d.fact(FIELDS["access"]["label"],value_label("access",p["access"]))
        d.data["metrics"]=["cpi","l1d_misses","time_us"]
        return d.data
    d.box(8,55,104,"Address","index")
    if level=="l3":
        d.label(61,131,value_label("l3_replacement",p["l3_replacement"]),13,AMBER)
    if level=="l2":
        d.label(60,133,"Banks × "+str(banks),12,TEAL)
    if level=="l1d" and field=="replacement":
        d.label(60,133,p["replacement"].upper(),13,AMBER)
    d.wire((112,81),(157,81))
    cols=min(ways,8)
    d.label(344,18,level_name+"   ·   "+str(ways)+"-way",15,TEAL)
    for r in range(min(3,sets)):
        last=(r==2 and sets>3)
        idx=sets-1 if last else r
        y=33+r*38
        d.label(167,y+18,("⋮ " if last else "")+str(idx),12,MUTED)
        for col in range(cols):
            x=202+col*min(42,284/cols)
            d.rect(x,y,min(38,269/cols),27,"#356c70" if r==1 else "#294854",4)
        if ways>cols: d.label(511,y+18,"…",15,TEAL)
    d.label(337,156,str(sets)+" × "+str(ways)+" × "+str(line)+" B / bank",13,AMBER)
    return d.data


def ram_diagram(p, actual):
    ddr=p["dram_type"]
    spec=dict(channels=p["mem_channels"],ranks=2,banks=16 if ddr=="ddr4_2400" else 8,
              groups=4 if ddr=="ddr4_2400" else 0,policy=p["page_policy"])
    spec.update(actual.get("dram",{}))
    d=Diagram(value_label("dram_type",ddr),tr("کنترلر نشانی را به کانال، رتبه و بانک می‌فرستد. دسترسی به ردیف باز می‌تواند نیاز به فعال‌سازی ردیف دیگری را کم کند. شکل، یک بانک نمونه را باز می‌کند."))
    n=spec["channels"]
    rate={"ddr3_1600":1600,"ddr3_2133":2133,"ddr4_2400":2400}[ddr]
    d.fact(FIELDS["ram_mib"]["label"],str(p["ram_mib"])+" MiB")
    d.fact(FIELDS["mem_channels"]["label"],n);d.fact(tr("رتبه در هر کانال"),spec["ranks"])
    d.fact(tr("بانک در هر رتبه"),spec["banks"])
    if spec["groups"]: d.fact(tr("گروه‌های بانک در هر رتبه"),spec["groups"])
    d.fact(FIELDS["page_policy"]["label"],spec["policy"])
    d.data["metrics"]=["dram_read_bw","dram_latency_ns","dram_row_hit"]
    ys=[80+(i-(n-1)/2)*31 for i in range(n)]
    d.box(8,54,110,"Address",str(p["ram_mib"])+" MiB")
    d.label(64,130,str(rate)+" MT/s",13,TEAL)
    d.wire((118,80),(134,80));d.wire((134,min(ys)),(134,max(ys)))
    for i,y in enumerate(ys):
        d.wire((134,y),(153,y));d.rect(153,y-12,80,24,"#376667" if i==0 else "#284652")
        d.label(193,y+5,"CH "+str(i),13)
    d.wire((233,ys[0]),(245,ys[0]),(245,80),(263,80))
    d.box(263,54,100,"Ranks","× "+str(spec["ranks"]))
    d.wire((363,80),(385,80));d.rect(385,23,195,118,"#2b4c58",8)
    d.label(482,44,("Groups × "+str(spec["groups"])+"  ·  " if spec["groups"] else "")+"Banks × "+str(spec["banks"]),13,INK)
    for i in range(spec["banks"]):
        cols=8; d.rect(398+(i%cols)*21,54+(i//cols)*17,16,12,AMBER if i==0 else "#7db6bd",2)
    d.rect(397,101,170,27,"#1b3842")
    d.label(482,119,"Row buffer",13,AMBER)
    d.label(482,157,spec["policy"],12,MUTED)
    return d.data


def core_layout(p, actual, attached):
    with_l3=attached and p["l3_kib"]>0
    count=actual.get("core_count",p["cores"])
    title = tr("پردازندهٔ تک‌هسته‌ای") if count==1 else tr("پردازندهٔ چندهسته‌ای")
    explanation = tr("هر هسته کش دستور و دادهٔ خصوصی دارد. هسته‌ها از L2 و حافظهٔ اصلی مشترک استفاده می‌کنند.") if attached else tr("در این پیکربندی، هر هسته از مسیر مستقیم به حافظهٔ اصلی وصل است.")
    if with_l3:
        explanation=tr("کش‌های L1 خصوصی‌اند. درخواست‌های هسته‌ها در L2 و سپس L3 مشترک بررسی می‌شوند و خطای آخرین سطح به RAM می‌رسد.")
    d=Diagram(title,explanation)
    core_name=p.get("processor_name") or CPU_MODELS[p["cpu"]][0]
    d.fact(FIELDS["cpu"]["label"],core_name)
    d.fact(FIELDS["cores"]["label"],count)
    d.fact(FIELDS["clock_mhz"]["label"],str(p["clock_mhz"])+" MHz")
    ys=[82+(i-(count-1)/2)*38 for i in range(count)]
    for i,y in enumerate(ys):
        d.rect(9,y-14,101,28,"#365c64",5)
        d.label(59,y+4,tr("هستهٔ {0}").format(i),14,INK)
        d.wire((110,y),(136,y))
        if attached:
            for j,label in enumerate(("L1I","L1D")):
                cy=y-8+j*16
                d.wire((136,y),(136,cy),(154,cy))
                d.rect(154,cy-7,71,14,"#2c5860",3)
                d.label(190,cy+4,label,11,TEAL)
                d.wire((225,cy),(254,cy),(254,y))
            d.wire((254,y),(291,y))
        else:
            d.wire((136,y),(291,y))
    d.wire((291,min(ys)),(291,max(ys)))
    if attached:
        l2=actual.get("cache",{}).get("l2")
        capacity=l2[0]//1024 if l2 else p["l2_kib"]
        if with_l3:
            d.wire((291,82),(302,82));d.box(302,56,73,"L2",str(capacity)+" KiB")
            d.wire((375,82),(389,82));d.box(389,56,79,"L3",str(p["l3_kib"])+" KiB",AMBER)
            d.wire((468,82),(487,82))
        else:
            d.wire((291,82),(316,82));d.box(316,56,114,tr("کش مشترک L2"),str(capacity)+" KiB",AMBER)
            d.wire((430,82),(467,82))
        d.fact(tr("کش خصوصی هر هسته"),"L1I + L1D")
    else:
        d.wire((291,82),(467,82))
    d.box(487 if with_l3 else 467,56,89 if with_l3 else 109,"DRAM",str(p["ram_mib"])+" MiB",BLUE)
    d.data["metrics"]=["time_us","speedup","efficiency"]
    return d.data


def ruby_network(p):
    count = p["cores"]
    single = p["noc_topology"] == "crossbar"
    d = Diagram(tr("کش‌های خصوصی و مسیر پیام‌های Garnet"),
                tr("هر هسته یک کش یکپارچهٔ ۳۲ کیبی‌بایتی دارد. دایرکتوری مالک خط را دنبال می‌کند. کنترلرها درخواست و داده را از مسیریاب‌های Garnet عبور می‌دهند."))
    endpoints = count + 1
    xs = [round(45 + i * 500 / (endpoints-1)) for i in range(endpoints)]
    for i, x in enumerate(xs):
        d.box(x-39, 6, 78, f"CPU {i}" if i<count else "DDR3",
              "Ruby L1" if i<count else tr("دایرکتوری"), TEAL if i<count else AMBER)
        if single:
            d.wire((x,58),(x,75),(295,75),(295,102))
        else:
            d.wire((x,58),(x,102))
            if i:
                d.wire((xs[i-1]+24,125),(x-24,125))
    for i,x in enumerate([295] if single else xs):
        d.box(x-24,102,48,f"R{i}",color=BLUE)
    d.fact(tr("پروتکل همدوسی"),"MI_example")
    d.fact(tr("مسیریاب‌های شبکه"), 1 if single else endpoints)
    d.fact(tr("تأخیر هر پیوند"), str(p["link_cycles"])+" cyc")
    d.fact(tr("اندازهٔ خط و فلیت"),"64 B / 16 B")
    d.data["metrics"] = ["line_invalidations","noc_packets","noc_flits","noc_latency","noc_hops"]
    return d.data


def structures(lesson, p, actual=None, field=None):
    actual=actual or {}
    if lesson=="coherence":
        return {"ruby":ruby_network(p), "cpu":cpu_diagram(p,True), "ram":ram_diagram(p,actual)}
    attached=bool(actual["cache"]) if "cache" in actual else lesson!="hello" and p["cpu"]!="noncaching"
    return {"cores":core_layout(p,actual,attached),
            "cpu":cpu_diagram({**p,**actual.get("cpu",{})},attached),
            **{level:cache_diagram(level,p,actual,attached,field) for level in ("l1i","l1d","l2","l3")},
            "ram":ram_diagram(p,actual)}
