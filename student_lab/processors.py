"""Immutable classroom processor definitions and compatibility with the local gem5."""
from i18n import LocalizedCatalog, tr
import fcntl
import hashlib
import json
import math
import re
import subprocess
import tempfile
from functools import lru_cache
from pathlib import Path

from catalog import CPU_KNOBS, CPU_MODELS, check_value
from cpu_probe import EXACT_INT, MARKER, NATIVE

SIM_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]{0,95}")
STAT_NAME = re.compile(r"[A-Za-z][A-Za-z0-9_]*(?:\.[A-Za-z0-9_]+)*(?:::[A-Za-z0-9_+.-]+)?")
SUGGESTIONS = {
    "numCycles": ["چرخه‌های هستهٔ صفر", "cycle"],
    "thread_0.numInsts": ["دستورهای نهایی‌شدهٔ ریسمان صفر روی هستهٔ صفر", ""],
    "executeStats0.numLoadInsts": ["دستورهای بارگذاری هستهٔ صفر", ""],
    "fetchStats0.numFetchSuspends": ["توقف‌های واکشی دستور هستهٔ صفر", ""],
    "fetch2.totalInstructions": ["دستورهای رمزگشایی‌شده در Fetch2 هستهٔ صفر", ""],
    "executeStats0.numDiscardedOps": ["عملیات کنارگذاشته‌شدهٔ هستهٔ صفر", ""],
    "rename.ROBFullEvents": ["رخداد پرشدن ROB هستهٔ صفر", ""],
    "commit.branchMispredicts": ["انشعاب اشتباه هستهٔ صفر", ""],
    "commit.numCommittedDist::samples": ["نمونه‌های نهایی‌سازی هستهٔ صفر", ""],
}
SUGGESTED = {
    "o3": ["numCycles","commit.branchMispredicts","commit.numCommittedDist::samples","rename.ROBFullEvents"],
    "minor": ["numCycles","fetch2.totalInstructions","executeStats0.numDiscardedOps"],
    "timing": ["numCycles","fetchStats0.numFetchSuspends","executeStats0.numLoadInsts"],
    "atomic": ["numCycles","thread_0.numInsts","executeStats0.numLoadInsts"],
    "noncaching": ["numCycles","thread_0.numInsts","executeStats0.numLoadInsts"],
}


SUGGESTIONS = LocalizedCatalog(SUGGESTIONS)


def canonical(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False)


def profile_id(profile):
    return "user_" + hashlib.sha256(canonical(profile).encode()).hexdigest()[:20]


def normalize(profile):
    keys = {"version", "name", "family", "simobject", "config_type", "parameters", "native", "counters"}
    if not isinstance(profile, dict) or set(profile) != keys or type(profile["version"]) is not int or profile["version"] != 1:
        raise ValueError(tr("ساختار تعریف پردازنده معتبر نیست. فایل JSON پردازنده را انتخاب کنید."))
    family, name = profile["family"], profile["name"]
    if not isinstance(family, str) or family not in CPU_MODELS:
        raise ValueError(tr("خانوادهٔ پردازنده پشتیبانی نمی‌شود."))
    if not isinstance(name, str) or not 1 <= len(name.strip()) <= 48 or not all(c.isprintable() or c=="\u200c" for c in name):
        raise ValueError(tr("برای پردازنده نامی خوانا با حداکثر ۴۸ نویسه وارد کنید."))
    if not all(isinstance(profile[k], str) and SIM_NAME.fullmatch(profile[k]) for k in ("simobject", "config_type")):
        raise ValueError(tr("نام کلاس پردازنده معتبر نیست."))
    values, native, counters = (profile[k] for k in ("parameters", "native", "counters"))
    if not isinstance(values, dict) or any(k!="clock_mhz" and family not in CPU_KNOBS.get(k, []) for k in values):
        raise ValueError(tr("تنظیمات پردازنده با خانوادهٔ انتخابی سازگار نیست."))
    for key, value in values.items():
        check_value(key, value)
    if not isinstance(native, dict):
        raise ValueError(tr("تنظیمات کلاس پردازنده معتبر نیست."))
    for key, value in native.items():
        bounds = NATIVE.get(family, {}).get(key, (-EXACT_INT, EXACT_INT))
        if not SIM_NAME.fullmatch(key) or type(value) is not int or not bounds[0] <= value <= bounds[1]:
            raise ValueError(tr("مقدار پارامتر {0} برای این کلاس معتبر نیست.").format(key))
    if (not isinstance(counters, list) or len(counters)>4 or
            any(not isinstance(s,str) or len(s)>96 or not STAT_NAME.fullmatch(s) for s in counters)
            or len(counters)!=len(set(counters))):
        raise ValueError(tr("تا چهار نام متفاوت از شمارنده‌های هسته را به شکل numCycles یا commit.branchMispredicts وارد کنید."))
    return {**profile, "name": name.strip()}


@lru_cache(maxsize=6)
def _probe(path, identity):
    script = Path(__file__).with_name("cpu_probe.py").resolve()
    with tempfile.TemporaryDirectory(prefix="gem5-classroom-cpus-") as tmp:
        try:
            proc = subprocess.run([path, "--listener-mode=off", "--outdir="+tmp, str(script)], cwd=tmp,
                                  capture_output=True, timeout=30, text=True, errors="replace")
        except (OSError, subprocess.TimeoutExpired) as exc:
            raise ValueError(tr("خواندن فهرست کلاس‌های gem5 ممکن نشد.")) from exc
    entries = [s[len(MARKER):] for s in proc.stdout.splitlines() if s.startswith(MARKER)]
    if proc.returncode or not entries:
        raise ValueError(tr("gem5 فهرست کلاس‌های پردازندهٔ این ساخت را برنگرداند."))
    return json.loads(entries[-1])


def available(engine):
    if not engine.get("ready"):
        raise ValueError(tr("برای بررسی کلاس‌های پردازنده، ابتدا gem5 را متصل کنید."))
    path = Path(engine["path"])
    try:
        st = path.stat()
    except OSError as exc:
        raise ValueError(tr("فایل اجرایی gem5 در مسیر ذخیره‌شده پیدا نشد.")) from exc
    return _probe(str(path), (st.st_dev, st.st_ino, st.st_size, st.st_mtime_ns))


def verify(profile, classes):
    actual = classes.get(profile["simobject"])
    if (not actual or actual["family"] != profile["family"] or actual["config_type"] != profile["config_type"]
            or not set(profile["native"]).issubset(actual["native"])):
        raise ValueError(tr("کلاس {0} با این تنظیمات در gem5 متصل در دسترس نیست.").format(profile['simobject']))
    for key, value in profile["native"].items():
        lo, hi = actual["native"][key]
        if not lo <= value <= hi:
            raise ValueError(tr("پارامتر {0} در این کلاس باید بین {1} و {2} باشد.").format(key, lo, hi))


def library(output):
    path = output / ".processors.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return {}


def save(output, engine, incoming):
    profile = normalize(incoming)
    verify(profile, available(engine))
    key = profile_id(profile)
    output.mkdir(parents=True, exist_ok=True)
    with (output/".processors.lock").open("a") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        entries = library(output)
        if key not in entries:
            entries[key] = profile
            with tempfile.NamedTemporaryFile(mode="w", encoding="utf-8", dir=output, delete=False) as tmp:
                tmp.write(canonical(entries) + "\n")
            Path(tmp.name).replace(output/".processors.json")
    return {"id": key, "processor": profile}


def stat_key(stat):
    return "core_stat_" + hashlib.sha256(stat.encode()).hexdigest()[:20]


def metric_definitions(profiles):
    return {stat_key(s): SUGGESTIONS.get(s, [s+tr(" · هستهٔ صفر"), ""]) for profile in profiles for s in profile["counters"]}


def measure_counters(profile, stats, core):
    result = {}
    for stat in profile["counters"]:
        raw = stats.get(core+"."+stat)
        try:
            value = int(raw) if re.fullmatch(r"[+-]?\d+", str(raw)) else float(raw)
            if not math.isfinite(value):
                value = None
        except (ValueError, TypeError, OverflowError):
            value = None
        result[stat_key(stat)] = value
    return result
