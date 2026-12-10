"""Vector Persian reports and machine-readable measurements, generated offline."""
from i18n import language, LocalizedCatalog, tr
import csv
from math import isfinite
import re
import sys
from html import escape
from pathlib import Path
from unicodedata import bidirectional

from architecture import ARCHITECTURE_VERSION, archived_core_activity, measured
from catalog import FIELDS, LESSONS, value_label
from measure import METRICS
from processors import metric_definitions, stat_key

ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(ROOT/"assets/pdf-runtime.zip"))
import arabic_reshaper
from bidi.algorithm import get_display
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

INK, MUTED, TEAL, PAPER, LINE = "#132E35", "#47616A", "#00776D", "#EDF6F3", "#D5E2DF"
FA = str.maketrans("0123456789.,", "۰۱۲۳۴۵۶۷۸۹٫٬")
SHORT = {"l1d_kib":"L1D (KiB)", "l1i_kib":"L1I (KiB)", "l2_kib":"L2 (KiB)", "l3_kib":"L3 (KiB)",
         "data_kib":"داده (KiB)", "clock_mhz":"MHz", "issue_width":"عرض صدور",
         "commit_width":"عرض نهایی‌سازی", "iq":"IQ", "lq":"LQ", "rob":"ROB",
         "cell_um2":"سلول (µm²)", "cpu":"CPU", "pattern":"الگو", "prefetch":"پیش‌واکشی",
         "cores":"هسته", "banks":"بانک", "assoc":"راه", "mshrs":"MSHR"}


SHORT = LocalizedCatalog(SHORT)
MEASUREMENT = re.compile(r"(?<![\w.])\d+(?:[.,٫٬]\d+)* (?:KiB|MiB|MHz|GHz|µs|ns|mm²|µm²)\b")


def _has_rtl(text):
    return any(bidirectional(char) in {"AL", "R"} for char in text)


def _pdf_ltr(value):
    text = str(value)
    if language() == "fa" and not _has_rtl(text):
        # Keep a technical value together and separate it from adjacent RTL text.
        return "\u200f\u202a" + text.replace(" ", "\u00a0") + "\u202c\u200f"
    return text


def _pdf_source(text):
    if language() == "fa" and _has_rtl(text):
        return MEASUREMENT.sub(lambda match: _pdf_ltr(match[0]), text)
    return text


def _pdf_display(text):
    direction = "R" if language() == "fa" and _has_rtl(text) else None
    return get_display(arabic_reshaper.reshape(text), base_dir=direction).replace("\u200f", "")


def fmt(val):
    if val is None:
        return "—"
    if isinstance(val, int):
        return f"{val:,}".translate(FA if language() == "fa" else {})
    if isinstance(val, float):
        return (f"{val:,.6f}".rstrip("0").rstrip(".") or "0").translate(FA if language() == "fa" else {})
    return str(val)


def scenario(row):
    name = row["parameters"].get("processor_name")
    parts = [f"{SHORT.get(k, FIELDS[k]['label'])} = {name if k=='cpu' and name else value_label(k,v)}"
             for k, v in row["settings"].items()]
    if name and "cpu" not in row["settings"]:
        parts.insert(0, name)
    return "  /  ".join(parts) or tr("تنظیمات واردشده")


def notes(result):
    key, work = result["experiment"]["lesson"], result["workload"]
    if work == "coherence":
        return [tr("ردپای Ruby وضعیت هر خط دادهٔ آزمایش را پس از هر دسترسی نشان می‌دهد. در MI_example حتی خواندن یک هسته می‌تواند مالکیت را از هستهٔ دیگر بگیرد."),
                tr("زمان و شمارنده‌های Garnet کل برنامه، شامل واکشی دستور، داده و همگام‌سازی هسته‌ها را پوشش می‌دهند. تعداد بی‌اعتبارسازی‌ها فقط مربوط به خطوط دادهٔ آزمایش است.")]
    lines = []
    if work == "roi":
        lines.append(tr("زمان و شمارنده‌ها از حلقهٔ پیمایش داده پس از آماده‌سازی خوانده شده‌اند. وضعیت کش در شروع حلقه حفظ می‌شود. ترتیب تصادفی با بذر ثابت تولید می‌شود."))
    elif work == "parallel_roi":
        lines.append(tr("حجم کار ۶۴ KiB و سه پیمایش بین هسته‌های O3 تقسیم شده است. آمار از رسیدن آخرین هسته به WORKBEGIN تا رسیدن آخرین هسته به WORKEND ثبت می‌شود. حاصل سهم تک‌تک هسته‌ها کنترل شده است."))
        lines.append(tr("شتاب و بازده با زمان یک هسته برای همان الگوی دسترسی و همان ظرفیت L2 محاسبه می‌شوند."))
    elif work == "memory_total":
        lines.append(tr("زمان از شروع شبیه‌سازی تا خروج برنامه است و مقداردهی اولیه، پیمایش ترتیبی و خروج را در بر می‌گیرد. حاصل خواندن آرایه با مقدار مورد انتظار کنترل شده است."))
    elif work == "hello":
        lines.append(tr("بازه از شروع شبیه‌سازی تا خروج Hello World است. این آزمایش از یک هسته، اتصال مستقیم به حافظه و DDR3 با ظرفیت ۲۵۶ MiB استفاده می‌کند."))
    else:
        lines.append(tr("زمان کل از شروع شبیه‌سازی تا خروج آخرین هسته اندازه‌گیری می‌شود و هزینهٔ راه‌اندازی را هم دارد. تعداد جمع‌ها در مقایسهٔ هسته‌ها ثابت است."))
        lines.append(tr("شتاب از تقسیم زمان یک هسته بر زمان همان کار با چند هسته به دست می‌آید. بازده برابر شتاب تقسیم بر تعداد هسته‌هاست. این دو شاخص به حالت مرجع یک‌هسته‌ای با تنظیمات برابر نیاز دارند."))
        lines.append(tr("در حالت چندریسمانی، ریسمان‌های POSIX فضای نشانی مشترک دارند. در حالت چندپردازشی، هر پردازه سهم خود را در فضای نشانی مستقل جمع می‌زند."))
    cpus = {r["parameters"]["cpu"] for r in result["rows"]}
    if cpus.intersection(("atomic","noncaching")):
        lines.append(tr("مدل‌های اتمی چرخه‌ها را با تقریب ساده حساب می‌کنند. در NonCachingSimpleCPU درخواست‌ها از کش عبور نمی‌کنند. زمان این مدل‌ها معیار سرعت یک پردازندهٔ واقعی نیست."))
    if work != "hello" and cpus != {"noncaching"}:
        lines.append(tr("در پیکربندی کش‌دار، هر هسته کش دستور و دادهٔ خصوصی دارد. هسته‌ها از L2 و حافظهٔ اصلی مشترک استفاده می‌کنند. درصد خطای L1D از تقسیم خطاهای تقاضا بر دسترسی‌های تقاضا به دست می‌آید."))
    if key in ("issue", "commit", "rob", "lq", "iq", "branch", "cpu"):
        lines.append(tr("IPC و CPI از آمار هسته خوانده می‌شوند. نمونه‌های در سقف صدور یا نهایی‌سازی از توزیع همان مرحله استخراج شده‌اند. پرشدن IQ، LQ و ROB شمار رخدادهای مرحلهٔ rename است."))
    if key == "cacti":
        lines.append(tr("ضرایب CACTI 6.5 در فناوری ۳۲ نانومتر، ۳۰۰ کلوین، یک بانک و هشت راه از مدل‌های محاسبه‌شدهٔ کلاس گرفته شده‌اند. انرژی از شمار خواندن و نوشتن تقاضا در همین اجرای gem5 و نشتی در مدت حلقه به دست می‌آید. دامنهٔ این تخمین L1D است و پرکردن خط، پیش‌واکشی و نوشتن بازگشتی را کنار می‌گذارد."))
    if key == "energy":
        lines.append(tr("انرژی از جمع totalEnergy رتبه‌های DRAMPower و توان از averagePower به دست می‌آید. بازاجرای همسان، فرمان‌های پیش از حلقه را یک تیک پیش از صفر شدن آمار تخلیه می‌کند. دامنهٔ این مدل فقط DRAM است."))
    if key == "area":
        lines.append(tr("مساحت بر حسب mm² برابر مجموع بایت‌های دادهٔ L1I، L1D و L2 ضرب در ۸ و مساحت فرضی هر سلول بر حسب µm²، تقسیم بر یک میلیون است. برچسب، مدار جانبی و هسته خارج از مدل هستند."))
    if key == "ram":
        lines.append(tr("پهنای باند خواندن از بایت‌های خوانده‌شدهٔ کانال‌ها تقسیم بر زمان به دست می‌آید. تأخیر خواندن و نرخ برخورد ردیف بر تعداد برست‌های خواندن وزن‌دهی شده‌اند. بازه شامل شروع برنامه و مقداردهی نیز هست."))
    if key == "banks" or any(r["parameters"]["banks"] > 1 for r in result["rows"]):
        lines.append(tr("بانک‌ها بازه‌های آدرس درهم‌تنیده، ظرفیت کل ثابت و صف‌های مستقل دارند. اندازهٔ نوار برابر ظرفیت هر بانک تقسیم بر تعداد راه‌هاست."))
    if key == "cache_timing":
        lines.append(tr("پارامترهای tag_latency، data_latency و sequential_access در کش کلاسیک gem5 تغییر می‌کنند. این آزمایش زمان‌بندی آرایهٔ برچسب و داده را مدل می‌کند."))
    if key=="l3" or any(row["parameters"].get("l3_kib") for row in result["rows"]):
        lines.append(tr("نرخ برخورد L3 از برخوردهای تقاضا تقسیم بر دسترسی‌های تقاضا به دست می‌آید. تأخیر خطا از مجموع تیک‌های انتظار تقسیم بر تعداد خطاها محاسبه می‌شود. در حالت خاموش، L3 شمارنده‌ای ندارد."))
    return lines


def observation(result):
    rows = result["rows"]
    axes = list(result["experiment"]["sweep"])
    if not axes or len(rows) < 2:
        return ""
    first = rows[0]
    axis = next((key for key in axes if any(row["settings"][key] != first["settings"][key] for row in rows)), None)
    if axis is None:
        return ""
    others = [r for r in rows if r["settings"][axis] != first["settings"][axis] and all(
        r["settings"][k] == first["settings"][k] for k in axes if k != axis)]
    if not others:
        return ""
    second = others[0]
    times = (first["metrics"]["time_us"], second["metrics"]["time_us"])
    relative = round(abs(times[1]/times[0] - 1) * 100, 2)
    change = tr("ثابت ماند") if times[0] == times[1] else fmt(relative) + tr(" درصد ") + (tr("کم شد") if times[1] < times[0] else tr("بیشتر شد"))
    if axis == "cpu" and result["experiment"].get("processors"):
        return tr("بین حالت‌های {0} و {1}، با تغییر مدل پردازنده زمان شبیه‌سازی {2}.").format(fmt(first['case']), fmt(second['case']), change)
    return tr("بین حالت‌های {0} و {1}، فقط {2} تغییر کرد و زمان شبیه‌سازی {3}.").format(fmt(first['case']), fmt(second['case']), FIELDS[axis]['label'], change)


def localized_result(result):
    """Regenerate classroom prose from recorded numbers and immutable profile snapshots."""
    data = dict(result, language=language(), recorded_language=result.get("language", "fa"),
                observation=observation(result), method=notes(result))
    if "metric_definitions" in result:
        profiles = result["experiment"].get("processors", {})
        definitions = metric_definitions(profiles.values())
        data["metric_definitions"] = {key: definitions.get(key, label)
                                      for key, label in result["metric_definitions"].items()}
    return data


def chart_svg(path, result, metric):
    rows = result["rows"]
    values = [r["metrics"].get(metric) for r in rows]
    numbers = [0, *(v for v in values if v is not None)]
    low, high = min(numbers), max(numbers)
    direction = "ltr" if language() == "en" else "rtl"
    start, end = (30, 870) if direction == "ltr" else (870, 30)
    brand_anchor = "end" if direction == "ltr" else "start"
    scale = 720 / (high-low) if high != low else 0
    zero = 30-low*scale
    height = 88 + 48 * len(rows) + 32
    title, unit = {**METRICS, **result.get("metric_definitions", {})}[metric]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}" role="img">',
           f'<title>{escape(title)} {escape(unit)}</title><rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Tahoma,DejaVu Sans,sans-serif" fill="#132e35">',
           f'<text x="{start}" y="34" direction="{direction}" font-size="21">{escape(title)} {escape(unit)}</text>',
           f'<text x="{end}" y="34" text-anchor="{brand_anchor}" font-size="13" fill="#47616a">gem5 {escape(result["version"])}</text>']
    for i, (row, value) in enumerate(zip(rows, values)):
        y = 73 + i * 48
        width = (value or 0) * scale
        out.extend([f'<text x="{start}" y="{y}" direction="{direction}" font-size="14">{escape(scenario(row))}</text>',
                    f'<rect x="30" y="{y+9}" width="720" height="9" rx="4" fill="#edf6f3"/>',
                    f'<rect x="{zero+min(width,0):.2f}" y="{y+9}" width="{abs(width):.2f}" height="9" rx="4" fill="#00776d"/>',
                    f'<text x="870" y="{y+22}" text-anchor="end" font-size="13">{fmt(value)}</text>'])
    path.write_text("".join(out) + "</g></svg>", encoding="utf-8")


class ClassroomPDF:
    def __init__(self, path, result):
        pdfmetrics.registerFont(TTFont("LabFa", str(ROOT/"assets/Classroom.ttf")))
        self.c = Canvas(str(path), pagesize=A4, pageCompression=1)
        self.w, self.h = A4
        self.result = result
        self.c.setTitle(tr("گزارش آزمایش gem5 | ") + LESSONS[result["experiment"]["lesson"]]["title"])
        self.c.setAuthor("gem5 Classroom")
        self.page = 0

    def rect(self, x, y, w, h, color, radius=0):
        self.c.setFillColor(HexColor(color))
        self.c.roundRect(x, self.h-y-h, w, h, radius, stroke=0, fill=1)

    def text(self, x, y, s, size=10, color=INK, align="right", limit=None, physical=False):
        if language() == "en" and not physical:
            x = self.w - x
            align = {"left":"right", "right":"left", "center":"center"}[align]
        # ReportLab's embedded TTF receives joined glyph forms in visual order.
        display = _pdf_display(_pdf_source(str(s)))
        width = pdfmetrics.stringWidth(display, "LabFa", size)
        if limit and width > limit:
            size *= limit / width
        self.c.setFont("LabFa", size)
        self.c.setFillColor(HexColor(color))
        draw = {"left": self.c.drawString, "center": self.c.drawCentredString, "right": self.c.drawRightString}[align]
        draw(x, self.h-y, display)

    def wrap(self, text, width, size):
        lines = []
        line = ""
        for word in re.split(r"[ \t\r\n]+", _pdf_source(text).strip()):
            attempt = f"{line} {word}" if line else word
            if line and pdfmetrics.stringWidth(_pdf_display(attempt), "LabFa", size) > width:
                lines.append(line)
                line = word
            else:
                line = attempt
        if line:
            lines.append(line)
        return lines

    def paragraph(self, right, y, s, width, size=10.4):
        for line in self.wrap(s, width, size):
            self.text(right, y, line, size, limit=width)
            y += 18
        return y

    def header(self, title, sub, detail=None):
        self.page += 1
        self.rect(0, 0, self.w, 6, TEAL)
        self.text(38, 39, "gem5  /  CLASSROOM", 11.5, TEAL, "left")
        self.text(self.w-38, 39, tr("آزمایشگاه معماری کامپیوتر"), 11.5, MUTED)
        self.rect(38, 54, self.w-76, 80, INK, 10)
        self.text(self.w-54, 88, title, 21, "#FFFFFF", limit=self.w-115)
        self.text(self.w-54, 111 if detail else 114, sub, 10, "#C0EBE1", limit=self.w-115)
        if detail:
            self.text(self.w-54, 125, detail, 10, "#C0EBE1", limit=self.w-115)

    def footer(self):
        self.rect(38, self.h-49, self.w-76, 1, LINE)
        self.text(38, self.h-29, self.result["id"], 8.5, MUTED, "left")
        self.text(self.w-38, self.h-29, tr("صفحهٔ ") + fmt(self.page), 9, MUTED)
        self.c.showPage()


def draw_architecture(pdf, picture, left, top, width):
    """Render the editor's illustrated circuit as vector marks on the page."""
    scale = width / picture["width"]
    c = pdf.c
    def box(x,y,w,h,fill,r=0):
        pdf.rect(left+x*scale,top+y*scale,w*scale,h*scale,fill,r*scale)
    def wire(points, color, weight):
        pen = c.beginPath()
        for i,(x,y) in enumerate(points):
            px, py = left+x*scale, pdf.h-top-y*scale
            (pen.moveTo if i == 0 else pen.lineTo)(px,py)
        c.setStrokeColor(HexColor(color)); c.setLineWidth(weight*scale)
        c.drawPath(pen)
    box(0,0,picture["width"],picture["height"],"#12313B",7)
    for edge in picture["edges"]:
        wire(edge,"#81B9BB",2)
        x,y = edge[-1]
        previous = next((pt for pt in reversed(edge[:-1]) if pt!=edge[-1]),edge[0])
        dx,dy = x-previous[0],y-previous[1]
        distance = (dx*dx+dy*dy)**.5
        if distance:
            dx,dy=dx/distance,dy/distance
            wire([(x-6*dx+3*dy,y-6*dy-3*dx),(x,y),(x-6*dx-3*dy,y-6*dy+3*dx)],"#A5DAD1",1.7)
    for n in picture["nodes"]:
        x,y = n["x"],n["y"]
        on = n["key"] == picture["target"] or n.get("changed")
        box(x,y,106,77,"#FFD68F" if on else "#577581",8)
        border = 2.5 if on else 1
        box(x+border,y+border,106-2*border,77-2*border,"#204452" if on else "#193744",6)
        reading = n.get("reading")
        art, ox, oy = (.83,22,3) if reading else (1,15,7)
        for op in n["glyph"]:
            if op[0] == "rect":
                _,xx,yy,w,h,fill,r = op
                box(x+ox+xx*art,y+oy+yy*art,w*art,h*art,fill,r*art)
            else:
                wire([(x+ox+xx*art,y+oy+yy*art) for xx,yy in op[1]],op[2],op[3]*art)
        pdf.text(left+(x+53)*scale,top+(y+(45 if reading else 56))*scale,n["title"],14*scale,"#FFFFFF","center",physical=True)
        pdf.text(left+(x+53)*scale,top+(y+(58 if reading else 70))*scale,n["value"],11*scale,"#BCD4DA","center",99*scale,physical=True)
        if reading:
            pdf.text(left+(x+53)*scale,top+(y+72)*scale,reading,12*scale,"#FFDEA4","center",99*scale,physical=True)
        if on:
            box(x+6,y+5,6,6,"#FFD68F",2)


def draw_internal_structure(pdf, diagram, left, top, width):
    scale = width / diagram["width"]
    pdf.rect(left, top, width, scale*diagram["height"], "#173540", 7)
    for kind, *mark in diagram["marks"]:
        if kind == "rect":
            x, y, w, h, color, radius = mark
            pdf.rect(left+x*scale, top+y*scale, w*scale, h*scale, color, radius*scale)
        elif kind == "text":
            x, y, label, size, color = mark
            pdf.text(left+x*scale, top+y*scale, label, size*scale, color, "center", physical=True)
        elif kind == "line":
            points, color = mark
            line = pdf.c.beginPath()
            for i, (x, y) in enumerate(points):
                (line.lineTo if i else line.moveTo)(left+x*scale, pdf.h-top-y*scale)
            pdf.c.setStrokeColor(HexColor(color))
            pdf.c.setLineWidth(1.6*scale)
            pdf.c.drawPath(line)
    return top + diagram["height"]*scale


def structure_page(pdf, frames, key, result):
    target = frames[-1]["scene"]["target"]
    domain = {"dram":"ram", "prefetch":"l1d", "sram":"l1d", "cacti":"l1d"}.get(target, target)
    if result["workload"]=="coherence" and (key=="cores" or target in ("noc","ruby","directory")):
        domain = "ruby"
    elif key=="cores":
        domain = "cores"
    if domain not in ("ram", "l1d", "l1i", "l2", "l3", "cores", "ruby"):
        domain = "cpu"
    width = pdf.w-76
    pdf.header(tr("ساختار داخلی"), LESSONS[result["experiment"]["lesson"]]["title"]+"  /  "+FIELDS[key]["label"])
    y = 154
    for frame in frames:
        case, scene = frame["case"], frame["scene"]
        diagram = scene["internals"][domain]
        label = tr("حالت ")+fmt(case)+"   ·   "+diagram["title"]
        if str(scene["value"])!=diagram["title"]:
            label += "   ·   "+FIELDS[key]["label"]+" "+str(scene["value"])+" "+scene["unit"]
        pdf.text(pdf.w-38, y+8, label, 12, TEAL, limit=width)
        y = draw_internal_structure(pdf, diagram, 38, y+18, width) + 18
        y = pdf.paragraph(pdf.w-38, y, diagram["explanation"], width, 9.5)
        facts = "   |   ".join(f"{label}  {_pdf_ltr(value)}" for label,value in diagram["facts"])
        y = pdf.paragraph(pdf.w-38, y, facts, width, 9)
        row = next(r for r in result["rows"] if r["case"] == case)
        readings = []
        for metric in diagram["metrics"]:
            value = row["metrics"].get(metric)
            if value is not None:
                label, unit = METRICS[metric]
                reading = _pdf_ltr(f"{fmt(value)} {unit}".strip())
                readings.append(f"{label}  {reading}")
        readings = "   |   ".join(readings)
        if readings:
            y = pdf.paragraph(pdf.w-38, y, readings, width, 9)
        y += 14
    pdf.footer()


def metric_profiles(pdf, result):
    model = LESSONS[result["experiment"]["lesson"]]
    rows = result["rows"]
    if len(rows) < 2:
        return
    candidates = [k for k in model["metrics"] if k != "time_us"] + ["time_us"]
    chosen = [k for k in candidates if any(r["metrics"].get(k) is not None and isfinite(r["metrics"][k]) for r in rows)][:2]
    width = pdf.w-76
    for start in range(0,len(rows),8):
        batch = rows[start:start+8]
        pdf.header(tr("مقایسهٔ شاخص‌ها"), model["title"])
        y = pdf.paragraph(pdf.w-38,157,tr("هر سطر یک حالت است. جای نقطه، مقدار آن شاخص را روی مقیاس مشترک همهٔ حالت‌ها نشان می‌دهد."),width,10)+3
        for key in chosen:
            label, unit = METRICS[key]
            values = [r["metrics"][key] for r in rows if r["metrics"].get(key) is not None and isfinite(r["metrics"][key])]
            lo,hi = min(values),max(values)
            pdf.text(pdf.w-38,y+12,label+(" ("+unit+")" if unit else ""),12,TEAL)
            x1,x2=108,pdf.w-120
            pdf.text(x1,y+30,fmt(lo),9,MUTED,"center",physical=True)
            if hi!=lo:
                pdf.text(x2,y+30,fmt(hi),9,MUTED,"center",physical=True)
            for i,r in enumerate(batch):
                mid=y+42+i*16
                pdf.text(38,mid+3,tr("حالت ")+fmt(r["case"]),9,MUTED,"left",66,physical=True)
                pdf.rect(x1,mid,x2-x1,1.3,LINE)
                value = r["metrics"].get(key)
                if value is not None and isfinite(value):
                    x = x1 if hi==lo else x1+(x2-x1)*(value-lo)/(hi-lo)
                    pdf.rect(x-3,mid-2.5,6,6,TEAL,3)
                pdf.text(pdf.w-38,mid+3,fmt(value),9,INK,"right",76,physical=True)
            y += 57+16*len(batch)
        for row in batch:
            y = pdf.paragraph(pdf.w-38, y+3, tr("حالت ")+fmt(row["case"])+"   ·   "+scenario(row), width, 9)
        pdf.footer()


def architecture_pages(pdf, result, directory):
    doc = result["experiment"]
    axes = list(doc["sweep"])
    views = []
    for field in axes or [None]:
        first = measured(result,field,directory=directory)
        views.append(first)
        if field in ("cpu", "cores", "dram_type", "mem_channels", "cache_line_b", "l3_kib") and first["reference"]:
            baseline = next(r for r in result["rows"] if r["case"] == first["reference"]["case"])
            for row in result["rows"]:
                same_context = all(row["settings"][k] == baseline["settings"][k] for k in axes if k!=field)
                if same_context and row["case"] not in (baseline["case"], first["selected"]["case"]):
                    views.append(measured(result,field,row["case"],directory))
    for view in views:
        key = view["field"]
        frames = [f for f in (view["reference"],view["selected"]) if f]
        model = LESSONS[doc["lesson"]]
        pdf.header(tr("تغییر در معماری"), model["title"] + "  /  " + FIELDS[key]["label"])
        width = pdf.w-76
        y = pdf.paragraph(pdf.w-38, 157, frames[-1]["scene"]["explanation"], width, 10.2)+5
        if len(frames) == 2:
            caption = tr("اندازه‌گیری در حالت‌های {0} و {1}.").format(fmt(frames[0]['case']), fmt(frames[1]['case']))
            if key!="cpu" or not doc.get("processors"):
                caption += tr(" سایر تنظیمات مقایسه یکسان‌اند.")
        else:
            caption = tr("اندازه‌گیری این حالت در همان بازهٔ آماری آزمایش.")
        caption += tr(" عددهای طلایی روی قطعه‌ها از آمار همین حالت‌اند.")
        finding = view["finding"]

        headers = [tr("تغییر"), tr("مقدار انتخابی"), tr("مقدار مرجع"), tr("شاخص اندازه‌گیری")] if len(frames)==2 else [tr("مقدار"), tr("شاخص اندازه‌گیری")]
        col = width/len(headers)
        table_rows = []
        for metric in view["evidence"]:
            v, old = metric["value"], metric["before"]
            unit = metric["unit"]
            label = metric["label"] + (f" ({unit})" if unit else "")
            delta = "—" if old is None or v is None else fmt(abs(v-old))+(tr(" واحد درصد ") if unit=="%" else " ")+(tr("افزایش") if v>old else tr("کاهش") if v<old else tr("تغییر"))
            values = [delta,fmt(v),fmt(old),label] if len(frames)==2 else [fmt(v),label]
            cells = [pdf.wrap(value, col-12, 9.3) for value in values]
            table_rows.append((23 + 12*(max(map(len, cells))-1), cells))

        # Keep both diagrams on the same page as their measured comparison.
        text_height = 17 + 18*len(pdf.wrap(caption, width, 9.7))
        if finding:
            text_height += 10 + 18*len(pdf.wrap(finding, width, 9.5))
        table_height = 25 + sum(height for height, _ in table_rows)
        room = pdf.h-67 - y - 34*len(frames) - text_height - table_height
        diagram_ratio = sum(frame["scene"]["height"]/frame["scene"]["width"] for frame in frames)
        diagram_width = min(width, room/diagram_ratio)

        for frame in frames:
            pic = frame["scene"]
            label = tr("حالت {0}  |  {1}  |  {2}  {3} {4}").format(fmt(frame['case']), pic['part'], FIELDS[key]['label'], pic['value'], pic['unit'])
            pdf.text(pdf.w-38, y+12, label, 11, TEAL, limit=width)
            draw_architecture(pdf, pic, (pdf.w-diagram_width)/2, y+21, diagram_width)
            y += 34+diagram_width*pic["height"]/pic["width"]
        y = pdf.paragraph(pdf.w-38, y+14, caption, width, 9.7)+3
        if finding:
            y = pdf.paragraph(pdf.w-38, y+7, finding, width, 9.5)+3
        pdf.rect(38, y, width, 25, PAPER, 4)
        for i, label in enumerate(headers):
            pdf.text(38+(i+.5)*col, y+17, label, 9, TEAL, "center")
        y += 25
        for row_height, cells in table_rows:
            for i, lines in enumerate(cells):
                for j, line in enumerate(lines):
                    pdf.text(38+(i+.5)*col, y+16+12*j, line, 9.3, INK, "center", col-12)
            pdf.rect(38, y+row_height-1, width, .6, LINE)
            y += row_height
        pdf.footer()
        structure_page(pdf, frames, key, result)


def l3_pages(pdf, result):
    rows = result["rows"]
    if result["experiment"]["lesson"]!="l3" and not any(r["parameters"].get("l3_kib") for r in rows):
        return
    width = pdf.w-76
    columns = [("l3_accesses",tr("دسترسی‌ها"),""), ("l3_hits",tr("برخوردها"),""),
               ("l3_misses",tr("خطاها"),""), ("l3_hit_rate",tr("نرخ برخورد"),"%"),
               ("l3_miss_latency_ns",tr("تأخیر خطا"),"ns")]
    for begin in range(0,len(rows),8):
        pdf.header(tr("درخواست‌ها در کش L3"), LESSONS[result["experiment"]["lesson"]]["title"])
        y = pdf.paragraph(pdf.w-38,157,tr("هر سطر یک حالت است. طول بخش سبز سهم برخورد و بخش آبی سهم خطاست. خط تیره یعنی شاخصی برای آن حالت ثبت نشده است."),width,10)+4
        headers = [(tr("حالت"),""), ("L3","KiB"), *[(label,unit) for _,label,unit in columns]]
        col = width/len(headers)
        pdf.rect(38,y,width,32,PAPER,4)
        for i,(label,unit) in enumerate(headers):
            x = pdf.w-38-(i+.5)*col
            pdf.text(x,y+(13 if unit else 20),label,10,TEAL,"center",col-5)
            if unit:
                pdf.text(x,y+26,unit,8.5,MUTED,"center")
        y += 37
        for row in rows[begin:begin+8]:
            metrics=row["metrics"];capacity=row["parameters"].get("l3_kib",0)
            values=[fmt(row["case"]), fmt(capacity) if capacity else tr("خاموش")]
            for key,_,unit in columns:
                value = metrics.get(key)
                values.append(fmt(round(value,3) if unit and value is not None else value))
            for i,value in enumerate(values):
                pdf.text(pdf.w-38-(i+.5)*col,y+13,value,9.5,INK,"center",col-4)
            if metrics.get("l3_accesses"):
                hits=width*metrics["l3_hits"]/metrics["l3_accesses"]
                pdf.rect(38,y+22,width,7,"#355ca0",2)
                if hits:
                    pdf.rect(38,y+22,hits,7,TEAL,min(2,hits/2))
            else:
                pdf.rect(38,y+24,width,1,LINE)
            y += 52
        pdf.footer()


def core_activity_pages(pdf, result, directory):
    if result["workload"] not in ("processes","threads","parallel_roi","coherence"):
        return
    title = tr("فعالیت ثبت‌شدهٔ هر هسته")
    headers = [tr("حالت"), tr("شمارهٔ هسته"), tr("دستورهای نهایی‌شده"), tr("چرخه‌ها"), "IPC"]
    col = (pdf.w-76)/len(headers)
    y = None
    for row in result["rows"]:
        activity = row.get("core_activity")
        if activity is None and directory:
            activity = archived_core_activity(directory/f"case-{row['case']:03}", result["workload"], row["parameters"]["cores"])
        if not activity:
            continue
        if y is None or y+41+20*len(activity)>pdf.h-67:
            if y is not None:
                pdf.footer()
            pdf.header(title, LESSONS[result["experiment"]["lesson"]]["title"])
            y = 151
            pdf.rect(38,y,pdf.w-76,25,PAPER,4)
            for i,text in enumerate(headers):
                pdf.text(pdf.w-38-(i+.5)*col,y+17,text,9.5,TEAL,"center",col-6)
            y += 30
        label = "  ·  ".join([tr("حالت ")+fmt(row["case"]),scenario(row)])
        pdf.text(pdf.w-38,y+13,label,10,TEAL,limit=pdf.w-76)
        y += 20
        for item in activity:
            for i,key in enumerate(("case","core","instructions","cycles","ipc")):
                value = row["case"] if key=="case" else item[key]
                pdf.text(pdf.w-38-(i+.5)*col,y+12,fmt(value),9.2,INK,"center",col-6)
            pdf.rect(38,y+17,pdf.w-76,.6,LINE)
            y += 19
        y += 5
    if y is not None:
        pdf.footer()


def processor_pages(pdf, result):
    for ident, profile in result["experiment"].get("processors", {}).items():
        rows = [r for r in result["rows"] if r["parameters"].get("processor_id") == ident]
        counters = profile["counters"]
        for begin in range(0, len(rows), 8):
            pdf.header(profile["name"], tr("شناسنامهٔ پردازنده  /  RISC-V"))
            pdf.text(pdf.w-38, 163, tr("کلاس اجراشده در gem5"), 12, TEAL)
            pdf.text(38, 163, profile["simobject"], 12, INK, "left", 290)
            pdf.text(38, 181, ident[-10:], 8.5, MUTED, "left")
            y = pdf.paragraph(pdf.w-38, 202, tr("مقدارهای ذخیره‌شده در مدل. اگر پارامتری روی محور مقایسه باشد، مقدار همان حالت اعمال می‌شود."), pdf.w-76)
            entries = [(FIELDS[k]["label"], f"{value_label(k,v)} {FIELDS[k]['unit']}".strip()) for k,v in profile["parameters"].items()]
            entries += [(k,str(v)) for k,v in profile["native"].items()]
            for i,(label,val) in enumerate(entries):
                if i and i%40 == 0:
                    pdf.footer()
                    pdf.header(profile["name"], tr("ادامهٔ تنظیمات کلاس پردازنده"))
                    y = 172
                x = pdf.w-38-268*(i%2)
                yy = y+20*((i%40)//2)
                pdf.text(x, yy, label, 9.5, MUTED, limit=171)
                pdf.text(x-180, yy, val, 9.5, TEAL, "right", 60)
            on_page = (len(entries)-1)%40+1 if entries else 0
            y += 20*((on_page+1)//2)+29
            if y+135+24*min(len(rows)-begin,8)>pdf.h-68:
                pdf.footer()
                pdf.header(profile["name"], tr("اندازه‌گیری هستهٔ صفر"))
                y = 169
            pdf.text(pdf.w-38, y, tr("شمارنده‌های انتخابی هستهٔ صفر"), 13)
            y += 15
            if not counters:
                pdf.paragraph(pdf.w-38,y+12,tr("برای این مدل شمارندهٔ افزوده‌ای انتخاب نشده است."),pdf.w-76)
            else:
                for idx, stat in enumerate(counters, 1):
                    pdf.text(pdf.w-38,y+12,f"{fmt(idx)}  ·  {stat}",9.5,TEAL,limit=pdf.w-76)
                    y += 18
                y += 12
                col = (pdf.w-76)/(1+len(counters))
                pdf.rect(38,y,pdf.w-76,26,PAPER,4)
                for i,label in enumerate([tr("حالت"), *[tr("شمارندهٔ ")+fmt(j+1) for j in range(len(counters))]]):
                    pdf.text(pdf.w-38-(i+.5)*col,y+17,label,9,TEAL,"center",col-5)
                y += 26
                for row in rows[begin:begin+8]:
                    for i,value in enumerate([row["case"], *[row["metrics"].get(stat_key(s)) for s in counters]]):
                        pdf.text(pdf.w-38-(i+.5)*col,y+16,fmt(value),10,INK,"center",col-5)
                    pdf.rect(38,y+22,pdf.w-76,.6,LINE)
                    y += 24
                pdf.paragraph(pdf.w-38,y+20,tr("خط تیره یعنی gem5 در بازهٔ این حالت مقدار عددی برای آن شمارنده منتشر نکرده است."),pdf.w-76,9.5)
            pdf.footer()


def coherence_pages(pdf, result):
    if result["workload"] != "coherence":
        return
    operations = {"read":tr("خواندن"), "write":tr("نوشتن"), "reread":tr("بازخوانی")}
    for row in result["rows"]:
        trace = row["coherence"]
        cores = row["parameters"]["cores"]
        steps = trace["steps"]
        for offset in range(0,len(steps),16):
            pdf.header(tr("مالکیت خط کش پس از هر دسترسی"),
                       _pdf_ltr("Ruby MI_example / Garnet")+"   ·   "+tr("حالت ")+fmt(row["case"]),
                       scenario(row))
            y = pdf.paragraph(pdf.w-38,156,tr("هر سطر وضعیت خطی را نشان می‌دهد که همان هسته به آن دسترسی داشت. M مالک معتبر و I نسخهٔ نامعتبر است. سطر نوشتن مشخص شده است."),pdf.w-76,10)+8
            for key in ("noc_packets","noc_flits","noc_latency","time_us","line_invalidations","watched_access_ns"):
                name,unit=METRICS[key]
                pdf.text(pdf.w-42,y,name,9.5,MUTED)
                pdf.text(42,y,fmt(row["metrics"][key])+" "+unit,10,TEAL,"left")
                y += 17
            headers = [tr("گام"),tr("دسترسی"),"CPU","PA",tr("مقدار کلمه"),"tick",*[f"L1·C{i}" for i in range(cores)]]
            width = (pdf.w-76)/len(headers)
            y += 4
            pdf.rect(38,y,pdf.w-76,26,PAPER,4)
            for i,label in enumerate(headers):
                pdf.text(pdf.w-38-(i+.5)*width,y+17,label,9,TEAL,"center",width-5)
            y += 32
            for index,step in enumerate(steps[offset:offset+16], offset+1):
                line = step["line"]
                values = [fmt(index), operations[step["op"]], f"C{step['core']}", trace["addresses"][line], fmt(step["word"]),
                          fmt(step["tick"]), *step["states"][line]]
                if step["op"]=="write":
                    pdf.rect(38,y,pdf.w-76,22,"#E1F2E8",3)
                for i,value in enumerate(values):
                    pdf.text(pdf.w-38-(i+.5)*width,y+15,value,9.5,TEAL if value=="M" else INK,"center",width-6)
                pdf.rect(38,y+22,pdf.w-76,.6,LINE)
                y += 25
            pdf.footer()


def write_pdf(path, result, directory=None):
    pdf = ClassroomPDF(path, result)
    model = LESSONS[result["experiment"]["lesson"]]
    rows = result["rows"]
    focus = ["time_us","dram_bytes","l3_hit_rate"] if result["experiment"]["lesson"]=="l3" else model["metrics"]
    size = 6
    coherence_pages(pdf, result)
    architecture_pages(pdf, result, directory)
    peak = max(r["metrics"]["time_us"] for r in rows)
    for begin in range(0, len(rows), size):
        batch = rows[begin:begin+size]
        pdf.header(model["title"], model["question"])
        pdf.text(pdf.w-38, 159, tr("مقایسهٔ زمان شبیه‌سازی"), 14)
        scope = {"roi":tr("حلقهٔ اصلی"), "parallel_roi":tr("حلقهٔ مشترک هسته‌ها")}.get(result["workload"], tr("کل برنامه"))
        pdf.text(38, 159, "gem5 " + result["version"] + "  ·  RISC-V", 9.5, TEAL, "left")
        pdf.text(pdf.w-38, 181, tr("بازهٔ اندازه‌گیری {0}    |    واحد میکروثانیه    |    تعداد حالت‌ها {1}").format(scope, fmt(len(rows))), 9.6, MUTED)
        y = 205
        for row in batch:
            time_us = row["metrics"]["time_us"]
            pdf.text(pdf.w-38, y, f"{fmt(row['case'])}    {scenario(row)}", 10.1, limit=406)
            pdf.text(38, y, fmt(time_us), 10, TEAL, "left")
            pdf.rect(38, y+7, pdf.w-76, 5, PAPER, 2)
            pdf.rect(38, y+7, (pdf.w-76)*time_us/peak, 5, TEAL, 2)
            y += 37
        y += 19
        pdf.text(pdf.w-38, y, tr("شمارنده‌های همین بازه"), 14)
        y += 12
        columns = list(reversed(focus)) + [None]
        step = (pdf.w-76)/len(columns)
        headings = [METRICS[key] if key else (tr("حالت"), "") for key in columns]
        labels = [pdf.wrap(label, step-12, 9.8) for label, _ in headings]
        max_lines = max(map(len, labels))
        header_height = max(38, 14 + 11*max_lines + (13 if any(unit for _, unit in headings) else 0))
        pdf.rect(38, y, pdf.w-76, header_height, PAPER, 4)
        for i, (lines, (_, unit)) in enumerate(zip(labels, headings)):
            cx = 38 + (i+.5)*step
            for j, line in enumerate(lines):
                pdf.text(cx, y+15+11*j, line, 9.8, TEAL, "center", step-12)
            if unit:
                pdf.text(cx, y+17+11*max_lines, unit, 8.7, MUTED, "center")
        y += header_height
        for row in batch:
            for i,k in enumerate(columns):
                value = row["case"] if k is None else row["metrics"].get(k)
                pdf.text(38+(i+.5)*step, y+17, fmt(value), 9.5, INK, "center", step-8)
            pdf.rect(38, y+24, pdf.w-76, .6, LINE)
            y += 25
        if begin == 0 and result.get("observation"):
            pdf.rect(38, y+12, pdf.w-76, 52, PAPER, 5)
            pdf.paragraph(pdf.w-48, y+31, result["observation"], pdf.w-96, 10.1)
        else:
            pdf.text(pdf.w-38, y+31, tr("شرایط ثابت و روش محاسبه در صفحهٔ پایانی آمده‌اند."), 9.5, MUTED)
        pdf.footer()
    metric_profiles(pdf, result)
    l3_pages(pdf, result)
    core_activity_pages(pdf, result, directory)
    processor_pages(pdf, result)
    pdf.header(tr("روش آزمایش و تنظیمات"), model["title"])
    y = 163
    for line in notes(result):
        y = pdf.paragraph(pdf.w-40, y, line, pdf.w-82) + 8
    pdf.text(pdf.w-38, y+10, tr("تنظیمات ثابت"), 14, TEAL)
    y += 25
    sweep = result["experiment"]["sweep"]
    params = {k:v for k,v in model["base"].items() if k not in sweep}
    params.update({k:v for k,v in result["experiment"]["parameters"].items() if k not in sweep})
    full = rows[0]["parameters"]
    # Older result rows predate optional L3 parameters.
    params = {k:v for k,v in params.items() if k in full}
    if not any(r["parameters"].get("l3_kib") for r in rows):
        params = {k:v for k,v in params.items() if not k.startswith("l3_") or k=="l3_kib"}
    fixed = ["cpu", "cores", "clock_mhz"]
    if result["workload"] not in ("hello","coherence"):
        fixed += ["l1i_kib", "l1d_kib", "l2_kib", "prefetch"]
    for k in fixed:
        if k not in sweep and len({r["parameters"][k] for r in rows}) == 1:
            params.setdefault(k, full[k])
    cpus = {row["parameters"]["cpu"] for row in rows}
    availability = model.get("availability", {})
    params = {k:v for k,v in params.items() if k not in availability or cpus.issubset(availability[k])}
    if result["experiment"].get("processors"):
        effective = lambda r,k: r["parameters"].get("processor_name",r["parameters"][k]) if k=="cpu" else r["parameters"][k]
        params = {k:effective(rows[0],k) for k in params if len({effective(r,k) for r in rows})==1}
    for i,(k,v) in enumerate(params.items()):
        col = i % 2
        x = pdf.w-38-col*262
        label = FIELDS[k]["label"].split(" (")[0]
        unit = FIELDS[k]["unit"]
        if k=="l3_kib" and v==0:
            val, unit = tr("خاموش"), ""
        else:
            val = str(v) if isinstance(v, (int, float)) else value_label(k, v)
        baseline = y+(i//2)*23
        pdf.text(x, baseline, label, 9.2, limit=146)
        pdf.text(x-246, baseline, f"{val} {unit}".strip(), 9.2, TEAL, "left", 88)
        pdf.rect(x-246, baseline+6, 246, .5, LINE)
    y += ((len(params)+1)//2)*23 + 20
    pdf.text(pdf.w-38, y, tr("اثر انگشت برنامهٔ مهمان  /  SHA-256"), 9.8, MUTED)
    pdf.text(pdf.w-38, y+20, result["guest_sha256"], 9, INK)
    pdf.footer()
    pdf.c.save()


def make_reports(directory, result):
    result["architecture_version"] = ARCHITECTURE_VERSION
    result["observation"] = observation(result)
    rows = result["rows"]
    keys = list(dict.fromkeys(k for row in rows for k in row["metrics"]))
    if result["experiment"]["lesson"]=="l3" or any(row["parameters"].get("l3_kib") for row in rows):
        keys = list(dict.fromkeys([*keys, *(k for k in METRICS if k.startswith("l3_"))]))
    params = list(result["experiment"]["parameters"])
    profiles = result["experiment"].get("processors", {})
    used = [profiles[i] for i in dict.fromkeys(r["parameters"].get("processor_id") for r in rows) if i]
    params = list(dict.fromkeys([*params, *(k for profile in used for k in profile["parameters"])]))
    native = list(dict.fromkeys(k for profile in used for k in profile["native"]))
    stat_headers = {stat_key(s):"core0."+s for profile in used for s in profile["counters"]}
    with (directory/"measurements.csv").open("w", newline="", encoding="utf-8-sig") as f:
        metadata = ["processor_id", "processor_name", "processor_class"] if used else []
        writer = csv.DictWriter(f, fieldnames=["case", *metadata, *params, *("simobject."+k for k in native), *(stat_headers.get(k,k) for k in keys)])
        writer.writeheader()
        for row in rows:
            p = row["parameters"]
            meta = {k:p.get(k, "") for k in metadata}
            if meta.get("processor_name","").startswith(("=", "+", "-", "@")):
                meta["processor_name"] = "'"+meta["processor_name"]
            values = {k: p[k] for k in params}
            for key, value in profiles.get(p.get("processor_id"), {}).get("native", {}).items():
                values["simobject."+key] = value
            writer.writerow({"case": row["case"], **meta, **values, **{stat_headers.get(k,k):v for k,v in row["metrics"].items()}})
    for metric in [*LESSONS[result["experiment"]["lesson"]]["metrics"], *result.get("metric_definitions", {})]:
        chart_svg(directory/("chart-"+metric+".svg"), result, metric)
    write_pdf(directory/"report.pdf", result, directory)

