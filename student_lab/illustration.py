"""Vector drawings of the classroom's architectural components for SVG and PDF."""
from i18n import LocalizedCatalog, tr
import math

PARTS = {
    "ruby": ("Ruby L1", "کش خصوصی همدوس", "cache"),
    "noc": ("Garnet", "شبکهٔ روی تراشه", "lanes"),
    "directory": ("دایرکتوری", "کنترلر دایرکتوری", "cache"),
    "core": ("CPU", "هستهٔ پردازنده", "chip"), "work": ("Workload", "برنامهٔ مهمان", "work"),
    "l1i": ("L1I", "کش دستور سطح یک", "cache"), "l1d": ("L1D", "کش دادهٔ سطح یک", "cache"),
    "l3": ("L3", "کش مشترک سطح سوم", "cache"),
    "l2": ("L2", "کش سطح دو", "cache"), "dram": ("DDR3", "حافظهٔ اصلی", "dram"),
    "prefetch": ("Prefetch", "پیش‌واکش", "predict"), "sram": ("SRAM", "آرایهٔ سلول‌های حافظه", "cache"),
    "cacti": ("CACTI", "مدل انرژی و مساحت", "energy"),
    "rename": ("Rename", "تغییر نام ثبات‌ها", "lanes"), "dispatch": ("Dispatch", "توزیع دستورها", "lanes"),
    "iq": ("IQ", "صف دستور", "queue"), "lq": ("LQ", "صف بارگذاری", "queue"), "rob": ("ROB", "بافر بازترتیب", "queue"),
    "issue": ("Issue", "صدور دستور", "lanes"), "commit": ("Commit", "نهایی‌سازی دستور", "lanes"),
    "execute": ("Execute", "اجرای دستور", "execute"), "decode": ("Decode", "رمزگشایی دستور", "decode"),
    "predict": ("Predictor", "پیش‌بینی انشعاب", "predict"), "fetch": ("Fetch", "واکشی دستور", "work"),
    "fetch1": ("Fetch1", "واکشی اول", "work"), "fetch2": ("Fetch2", "واکشی دوم", "work"),
}
PALETTE = {"chip":"#87E2BE", "work":"#9FCFFF", "cache":"#79CFD1", "dram":"#A9C6FF", "predict":"#D7AEF0",
           "energy":"#FFD28B", "lanes":"#ABAFF8", "queue":"#A9C6FF", "execute":"#E7B5D9", "decode":"#A4DED2"}

PARTS = LocalizedCatalog(PARTS)


def glyph(key, p, field=None):
    kind = PARTS[key][2]
    shapes = []
    color, dim, base = PALETTE[kind], "#72969D", "#203E4B"
    def rect(x,y,w,h,fill,r=1):
        shapes.append(["rect",x,y,w,h,fill,r])
    def line(points,stroke=color,width=2):
        shapes.append(["line",points,stroke,width])
    if kind == "chip":
        for i in range(7):
            x = 20+i*6
            rect(x,0,2,5,dim); rect(x,29,2,5,dim)
        for i in range(4):
            rect(12,7+i*6,7,2,dim); rect(58,7+i*6,7,2,dim)
        rect(18,4,40,26,color,4); rect(21,7,34,20,base,3)
        if p["cores"]>1 or p["cpu"]=="minor":
            n = p["cores"] if p["cores"]>1 else 4
            for i in range(n):
                rect(24+(i%2)*15,10+(i//2)*8,12,5,color)
        elif p["cpu"]=="o3":
            for i in range(3):
                line([[24,11+i*5],[32,11+i*5],[43,21-i*5],[52,21-i*5]],color,1.3)
        elif p["cpu"]=="noncaching":
            line([[23,17],[53,17],[47,12]],color,2.5)
        elif p["cpu"]=="atomic":
            rect(29,10,17,14,color,2)
        else:
            rect(24,12,8,10,color); line([[34,17],[51,17]],color,2)
    elif field == "mshrs":
        slots = min(9, max(2, round(math.log2(p[field]))+1))
        for i in range(slots):
            rect(6+i*7,4,5,11,color)
            rect(6+i*7,20,5,10,dim)
    elif field in ("tag_cycles","data_cycles","access"):
        delay = p.get(field) if field!="access" else (2 if p[field]=="sequential" else 0)
        rect(4,4,27,9,color); rect(4+min(delay,12)*3,21,30,9,dim)
    elif field == "replacement":
        order = {"lru":[0,1,2,3], "fifo":[3,2,1,0], "random":[2,0,3,1]}[p[field]]
        for x,age in enumerate(order):
            rect(6+16*x,4+age*3,11,23-age*3,color if age==3 else dim)
    elif kind == "cache":
        capacity = p.get({"l1i":"l1i_kib","l1d":"l1d_kib","l2":"l2_kib","l3":"l3_kib"}.get(key,"l1d_kib"),32)
        cols = min(9,max(3,round(math.log2(max(1,capacity)))-1))
        if field in ("assoc","l2_assoc","l3_assoc"): cols = min(10,1+round(math.log2(p[field]))*2)
        for i in range(cols):
            for j in range(3):
                rect(5+i*7,4+j*9,5,6,color if j!=2 else dim)
        for i in range(p["banks"] if key=="l2" else 1):
            rect(5+i*8,32,5,1.5,color)
    elif kind == "dram":
        rect(2,5,72,23,color,3); rect(4,7,68,18,base,2)
        for i in range(4):
            rect(8+i*15,10,10,12,color)
        for i in range(12):
            rect(7+i*5,28,3,4,"#E7BB77")
    elif kind == "queue":
        slots = min(10,max(3,round(math.log2(p[key]))+1))
        line([[3,4],[3,29],[73,29],[73,4]],dim)
        for i in range(slots):
            rect(6+i*66/slots,8,66/slots-2,17,color)
    elif kind == "lanes":
        amount = p.get({"issue":"issue_width","commit":"commit_width"}.get(key),4)
        columns = 2 if amount>8 else 1
        lanes = (amount+columns-1)//columns
        for i in range(amount):
            y=(i%lanes+.5)*32/lanes; x=4+(i//lanes)*36; end=x+62/columns
            line([[x,y],[end,y]],color,1.6); line([[end-4,y-2],[end,y],[end-4,y+2]],color,1.3)
    elif kind == "predict":
        line([[5,17],[27,17],[43,5],[66,5]],color,3); line([[27,17],[43,29],[66,29]],dim,2)
        for x,y in ((4,14),(64,2),(64,26)):
            rect(x,y,7,7,color,2)
    elif kind=="work" and field in ("passes","data_kib","working_kib"):
        count = min(10,max(1,round(math.log2(p[field]))+1))
        for i in range(count):
            rect(4+i*7,5,5,23,color if i%2==0 else dim)
    elif kind == "work":
        ys = {"random":[22,5,26,10,18], "strided":[25,15,5,24,14], "sequential":[25,20,15,10,5]}[p["pattern"]]
        points = [[8+i*14,y] for i,y in enumerate(ys)]; line(points,dim)
        for x,y in points:
            rect(x-3,y-3,6,6,color)
    elif field in ("fetch_delay","decode_delay","minor_width"):
        for i in range(p[field]):
            rect(4+i*8,8,6,18,color)
    elif kind == "decode":
        for i in range(3):
            rect(5,4+10*i,18,5,color)
            line([[26,7+10*i],[36,7+10*i],[48,16],[66,16]],dim,1.5)
        rect(60,12,10,8,color)
    elif kind == "energy":
        line([[5,20],[21,20],[29,5],[38,29],[46,12],[53,20],[70,20]],color,3)
    else:
        line([[12,4],[32,9],[39,16],[44,9],[63,4],[63,24],[39,32],[12,24],[12,4]],color,2.5)
    return shapes
