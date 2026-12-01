"""Vector Persian reports and machine-readable measurements, generated offline."""
import csv
import sys
from html import escape
from pathlib import Path

from catalog import FIELDS, LESSONS, value_label
from measure import METRICS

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
SHORT = {"l1d_kib":"L1D (KiB)", "l1i_kib":"L1I (KiB)", "l2_kib":"L2 (KiB)",
         "data_kib":"داده (KiB)", "clock_mhz":"MHz", "issue_width":"عرض صدور",
         "commit_width":"عرض نهایی‌سازی", "iq":"IQ", "lq":"LQ", "rob":"ROB",
         "cell_um2":"سلول (µm²)", "cpu":"CPU", "pattern":"الگو", "prefetch":"پیش‌واکشی",
         "cores":"هسته", "banks":"بانک", "assoc":"راه", "mshrs":"MSHR"}


def fmt(val):
    if val is None:
        return "—"
    if isinstance(val, int):
        return f"{val:,}".translate(FA)
    if isinstance(val, float):
        return (f"{val:,.6f}".rstrip("0").rstrip(".") or "0").translate(FA)
    return str(val)


def scenario(row):
    return "  /  ".join(f"{SHORT.get(k, FIELDS[k]['label'])} = {value_label(k,v)}"
                       for k, v in row["settings"].items()) or "تنظیمات واردشده"


def notes(result):
    key, work = result["experiment"]["lesson"], result["workload"]
    lines = []
    if work == "roi":
        lines.append("زمان و شمارنده‌ها از حلقهٔ پیمایش داده پس از آماده‌سازی خوانده شده‌اند. وضعیت کش در شروع حلقه حفظ می‌شود. ترتیب تصادفی با بذر ثابت تولید می‌شود.")
    elif work == "parallel_roi":
        lines.append("حجم کار ۶۴ KiB و سه پیمایش بین هسته‌های O3 تقسیم شده است. آمار از رسیدن آخرین هسته به WORKBEGIN تا رسیدن آخرین هسته به WORKEND ثبت می‌شود. حاصل سهم تک‌تک هسته‌ها کنترل شده است.")
        lines.append("شتاب و بازده با زمان یک هسته برای همان الگوی دسترسی و همان ظرفیت L2 محاسبه می‌شوند.")
    elif work == "memory_total":
        lines.append("زمان از شروع شبیه‌سازی تا خروج برنامه است و مقداردهی اولیه، پیمایش ترتیبی و خروج را در بر می‌گیرد. حاصل خواندن آرایه با مقدار مورد انتظار کنترل شده است.")
    elif work == "hello":
        lines.append("بازه از شروع شبیه‌سازی تا خروج Hello World است. مدل یک هستهٔ TimingSimpleCPU و حافظهٔ DDR3 با ظرفیت ۲۵۶ MiB دارد.")
    else:
        lines.append("زمان کل از شروع شبیه‌سازی تا خروج آخرین هسته اندازه‌گیری می‌شود و هزینهٔ راه‌اندازی را هم دارد. تعداد جمع‌ها در مقایسهٔ هسته‌ها ثابت است.")
        lines.append("شتاب از تقسیم زمان یک هسته بر زمان همان کار با چند هسته به دست می‌آید. بازده برابر شتاب تقسیم بر تعداد هسته‌هاست. این دو شاخص به حالت مرجع یک‌هسته‌ای با تنظیمات برابر نیاز دارند.")
        lines.append("در حالت چندریسمانی، ریسمان‌های POSIX فضای نشانی مشترک دارند. در حالت چندپردازشی، هر پردازه سهم خود را در فضای نشانی مستقل جمع می‌زند.")
    if work != "hello":
        lines.append("هر هسته کش دستور و دادهٔ خصوصی دارد. هسته‌ها از L2 و کنترلر DDR3 مشترک استفاده می‌کنند. درصد خطای L1D از تقسیم خطاهای تقاضا بر دسترسی‌های تقاضا به دست می‌آید.")
    if key in ("issue", "commit", "rob", "lq", "iq", "branch", "cpu"):
        lines.append("IPC و CPI از آمار هسته خوانده می‌شوند. نمونه‌های در سقف صدور یا نهایی‌سازی از توزیع همان مرحله استخراج شده‌اند. پرشدن IQ، LQ و ROB شمار رخدادهای مرحلهٔ rename است.")
    if key == "cacti":
        lines.append("ضرایب CACTI 6.5 در فناوری ۳۲ نانومتر، ۳۰۰ کلوین، یک بانک و هشت راه از مدل‌های محاسبه‌شدهٔ کلاس گرفته شده‌اند. انرژی از شمار خواندن و نوشتن تقاضا در همین اجرای gem5 و نشتی در مدت حلقه به دست می‌آید. دامنهٔ این تخمین L1D است و پرکردن خط، پیش‌واکشی و نوشتن بازگشتی را کنار می‌گذارد.")
    if key == "energy":
        lines.append("انرژی از جمع totalEnergy رتبه‌های DRAMPower و توان از averagePower به دست می‌آید. بازاجرای همسان، فرمان‌های پیش از حلقه را یک تیک پیش از صفر شدن آمار تخلیه می‌کند. دامنهٔ این مدل فقط DRAM است.")
    if key == "area":
        lines.append("مساحت بر حسب mm² برابر مجموع بایت‌های دادهٔ L1I، L1D و L2 ضرب در ۸ و مساحت فرضی هر سلول بر حسب µm²، تقسیم بر یک میلیون است. برچسب، مدار جانبی و هسته خارج از مدل هستند.")
    if key == "banks" or any(r["parameters"]["banks"] > 1 for r in result["rows"]):
        lines.append("بانک‌ها بازه‌های آدرس درهم‌تنیده، ظرفیت کل ثابت و صف‌های مستقل دارند. اندازهٔ نوار برابر ظرفیت هر بانک تقسیم بر تعداد راه‌هاست.")
    if key == "cache_timing":
        lines.append("پارامترهای tag_latency، data_latency و sequential_access در کش کلاسیک gem5 تغییر می‌کنند. این آزمایش زمان‌بندی آرایهٔ برچسب و داده را مدل می‌کند.")
    return lines


def observation(result):
    rows = result["rows"]
    axes = list(result["experiment"]["sweep"])
    if not axes or len(rows) < 2:
        return ""
    axis = axes[0]
    first = rows[0]
    others = [r for r in rows if r["settings"][axis] != first["settings"][axis] and all(
        r["settings"][k] == first["settings"][k] for k in axes[1:])]
    if not others:
        return ""
    second = others[0]
    times = (first["metrics"]["time_us"], second["metrics"]["time_us"])
    relative = round(abs(times[1]/times[0] - 1) * 100, 2)
    change = "ثابت ماند" if times[0] == times[1] else fmt(relative) + " درصد " + ("کم شد" if times[1] < times[0] else "بیشتر شد")
    return f"بین حالت‌های {fmt(first['case'])} و {fmt(second['case'])}، فقط {FIELDS[axis]['label']} تغییر کرد و زمان شبیه‌سازی {change}."


def chart_svg(path, result, metric):
    rows = result["rows"]
    values = [r["metrics"].get(metric) for r in rows]
    scale = max((v for v in values if v is not None), default=0) or 1
    height = 88 + 48 * len(rows) + 32
    title, unit = METRICS[metric]
    out = [f'<svg xmlns="http://www.w3.org/2000/svg" width="900" height="{height}" viewBox="0 0 900 {height}" role="img">',
           f'<title>{escape(title)} {escape(unit)}</title><rect width="100%" height="100%" fill="white"/>',
           '<g font-family="Tahoma,DejaVu Sans,sans-serif" fill="#132e35">',
           f'<text x="870" y="34" direction="rtl" font-size="21">{escape(title)} {escape(unit)}</text>',
           f'<text x="30" y="34" font-size="13" fill="#47616a">gem5 {escape(result["version"])}</text>']
    for i, (row, value) in enumerate(zip(rows, values)):
        y = 73 + i * 48
        width = 720 * (value or 0) / scale
        out.extend([f'<text x="870" y="{y}" direction="rtl" font-size="14">{escape(scenario(row))}</text>',
                    f'<rect x="30" y="{y+9}" width="720" height="9" rx="4" fill="#edf6f3"/>',
                    f'<rect x="30" y="{y+9}" width="{width:.2f}" height="9" rx="4" fill="#00776d"/>',
                    f'<text x="870" y="{y+22}" text-anchor="end" font-size="13">{fmt(value)}</text>'])
    path.write_text("".join(out) + "</g></svg>", encoding="utf-8")


class PersianPDF:
    def __init__(self, path, result):
        pdfmetrics.registerFont(TTFont("LabFa", str(ROOT/"assets/Classroom.ttf")))
        self.c = Canvas(str(path), pagesize=A4, pageCompression=1)
        self.w, self.h = A4
        self.result = result
        self.c.setTitle("گزارش آزمایش gem5 | " + LESSONS[result["experiment"]["lesson"]]["title"])
        self.c.setAuthor("gem5 Classroom")
        self.page = 0

    def rect(self, x, y, w, h, color, radius=0):
        self.c.setFillColor(HexColor(color))
        self.c.roundRect(x, self.h-y-h, w, h, radius, stroke=0, fill=1)

    def text(self, x, y, s, size=10, color=INK, align="right", limit=None):
        s = str(s)
        # ReportLab's embedded TTF receives joined glyph forms in visual order.
        display = get_display(arabic_reshaper.reshape(s))
        width = pdfmetrics.stringWidth(display, "LabFa", size)
        if limit and width > limit:
            size *= limit / width
        self.c.setFont("LabFa", size)
        self.c.setFillColor(HexColor(color))
        draw = {"left": self.c.drawString, "center": self.c.drawCentredString, "right": self.c.drawRightString}[align]
        draw(x, self.h-y, display)

    def paragraph(self, right, y, s, width, size=10.4):
        line = ""
        for word in s.split():
            attempt = (line + " " + word).strip()
            if pdfmetrics.stringWidth(get_display(arabic_reshaper.reshape(attempt)), "LabFa", size) > width and line:
                self.text(right, y, line, size)
                y += 18
                line = word
            else:
                line = attempt
        if line:
            self.text(right, y, line, size)
            y += 18
        return y

    def header(self, title, sub):
        self.page += 1
        self.rect(0, 0, self.w, 6, TEAL)
        self.text(38, 39, "gem5  /  CLASSROOM", 11.5, TEAL, "left")
        self.text(self.w-38, 39, "آزمایشگاه معماری کامپیوتر", 11.5, MUTED)
        self.rect(38, 54, self.w-76, 80, INK, 10)
        self.text(self.w-54, 88, title, 21, "#FFFFFF", limit=self.w-115)
        self.text(self.w-54, 114, sub, 10, "#C0EBE1", limit=self.w-115)

    def footer(self):
        self.rect(38, self.h-49, self.w-76, 1, LINE)
        self.text(38, self.h-29, self.result["id"], 8.5, MUTED, "left")
        self.text(self.w-38, self.h-29, "صفحهٔ " + fmt(self.page), 9, MUTED)
        self.c.showPage()


def write_pdf(path, result):
    pdf = PersianPDF(path, result)
    model = LESSONS[result["experiment"]["lesson"]]
    rows = result["rows"]
    focus = model["metrics"]
    size = 6
    peak = max(r["metrics"]["time_us"] for r in rows)
    for begin in range(0, len(rows), size):
        batch = rows[begin:begin+size]
        pdf.header(model["title"], model["question"])
        pdf.text(pdf.w-38, 159, "مقایسهٔ زمان شبیه‌سازی", 14)
        scope = {"roi":"حلقهٔ اصلی", "parallel_roi":"حلقهٔ مشترک هسته‌ها"}.get(result["workload"], "کل برنامه")
        pdf.text(38, 159, "gem5 " + result["version"] + "  ·  RISC-V", 9.5, TEAL, "left")
        pdf.text(pdf.w-38, 181, f"بازهٔ اندازه‌گیری {scope}    |    واحد میکروثانیه    |    تعداد حالت‌ها {fmt(len(rows))}", 9.6, MUTED)
        y = 205
        for row in batch:
            time_us = row["metrics"]["time_us"]
            pdf.text(pdf.w-38, y, f"{fmt(row['case'])}    {scenario(row)}", 10.1, limit=406)
            pdf.text(38, y, fmt(time_us), 10, TEAL, "left")
            pdf.rect(38, y+7, pdf.w-76, 5, PAPER, 2)
            pdf.rect(38, y+7, (pdf.w-76)*time_us/peak, 5, TEAL, 2)
            y += 37
        y += 19
        pdf.text(pdf.w-38, y, "شمارنده‌های همین بازه", 14)
        y += 12
        columns = list(reversed(focus)) + [None]
        step = (pdf.w-76)/len(columns)
        pdf.rect(38, y, pdf.w-76, 38, PAPER, 4)
        for i,k in enumerate(columns):
            cx = 38 + (i+.5)*step
            label, unit = METRICS[k] if k else ("حالت", "")
            pdf.text(cx, y+16, label, 9.8, TEAL, "center", step-6)
            if unit:
                pdf.text(cx, y+30, unit, 8.7, MUTED, "center")
        y += 38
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
            pdf.text(pdf.w-38, y+31, "شرایط ثابت و روش محاسبه در صفحهٔ پایانی آمده‌اند.", 9.5, MUTED)
        pdf.footer()
    pdf.header("روش آزمایش و تنظیمات", model["title"])
    y = 163
    for line in notes(result):
        y = pdf.paragraph(pdf.w-40, y, line, pdf.w-82) + 8
    pdf.text(pdf.w-38, y+10, "تنظیمات ثابت", 14, TEAL)
    y += 25
    sweep = result["experiment"]["sweep"]
    params = {k:v for k,v in model["base"].items() if k not in sweep}
    params.update({k:v for k,v in result["experiment"]["parameters"].items() if k not in sweep})
    full = rows[0]["parameters"]
    fixed = ["cpu", "cores", "clock_mhz"]
    if result["workload"] != "hello":
        fixed += ["l1i_kib", "l1d_kib", "l2_kib", "prefetch"]
    for k in fixed:
        if k not in sweep and len({r["parameters"][k] for r in rows}) == 1:
            params.setdefault(k, full[k])
    for i,(k,v) in enumerate(params.items()):
        col = i % 2
        x = pdf.w-38-col*262
        label = FIELDS[k]["label"].split(" (")[0]
        val = str(v) if isinstance(v, (int, float)) else value_label(k, v)
        baseline = y+(i//2)*23
        pdf.text(x, baseline, label, 9.2, limit=146)
        pdf.text(x-246, baseline, f"{val} {FIELDS[k]['unit']}".strip(), 9.2, TEAL, "left", 88)
        pdf.rect(x-246, baseline+6, 246, .5, LINE)
    y += ((len(params)+1)//2)*23 + 20
    pdf.text(pdf.w-38, y, "اثر انگشت برنامهٔ مهمان  /  SHA-256", 9.8, MUTED)
    pdf.text(38, y+20, result["guest_sha256"], 9, INK, "left")
    pdf.footer()
    pdf.c.save()


def make_reports(directory, result):
    result["observation"] = observation(result)
    rows = result["rows"]
    keys = list(dict.fromkeys(k for row in rows for k in row["metrics"]))
    params = list(result["experiment"]["parameters"])
    with (directory/"measurements.csv").open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=["case", *params, *keys])
        writer.writeheader()
        for row in rows:
            writer.writerow({"case": row["case"], **{k: row["parameters"][k] for k in params}, **row["metrics"]})
    for metric in LESSONS[result["experiment"]["lesson"]]["metrics"]:
        chart_svg(directory/("chart-"+metric+".svg"), result, metric)
    write_pdf(directory/"report.pdf", result)

