"""Find a compatible gem5 or install the pinned classroom build for this Linux host."""
from i18n import tr
import gzip
import os
import platform
import shutil
import subprocess
import sys
import sysconfig
import tarfile
import tempfile
import time
from pathlib import Path

from install_release import file_digest
from runner import ROOT, discover, load


VERSION = "26.0.0.0"
REVISION = "fed0e07e930fecf1e73dce94dd44e69a5bf70c46"
BUILD_PACKAGES = ("build-essential", "scons", "m4", "python3-dev", "zlib1g-dev")
ARM_RUNTIME = ("libpython3.12t64", "libstdc++6", "zlib1g")
ASSETS = ROOT / "engine"


class NeedEngine(ValueError):
    pass


class HostPackages(Exception):
    def __init__(self, code):
        self.code = code


def packages(names, code, windows_host, announce):
    announce("install", tr("نصب پیش‌نیازهای Ubuntu"), " ".join(names))
    if windows_host:
        raise HostPackages(code)
    if not shutil.which("apt-get"):
        raise ValueError(tr("نصب خودکار پیش‌نیازها به apt نیاز دارد. Ubuntu 24.04 پشتیبانی می‌شود."))
    privilege = [] if os.geteuid() == 0 else ["sudo"]
    subprocess.run([*privilege, "apt-get", "update"], check=True)
    subprocess.run([*privilege, "apt-get", "install", "-y", *names], check=True)


def installed(home, explicit=None):
    if explicit:
        found = discover(explicit)
        if not found["ready"]:
            raise NeedEngine(found["error"])
        return found
    if os.environ.get("GEM5_BIN"):
        # An explicitly selected, valid simulator takes precedence over a saved one.
        found = discover(os.environ["GEM5_BIN"])
        if found["ready"]:
            return found
    for saved in (home/"runs/.gem5-location.json", home/"engine-location.json"):
        try:
            path = Path(load(saved)["path"])
            if path.is_file():
                found = discover(path)
                if found["ready"]:
                    return found
        except (OSError, ValueError, TypeError, KeyError):
            pass
    return discover()


def asset(record):
    path = ASSETS / record["file"]
    if file_digest(path) != record["sha256"]:
        raise ValueError(tr("محتوای فایل با اثر انگشت بستهٔ نصب مطابقت ندارد. بستهٔ سالم را دوباره اجرا کنید."))
    return path


def native_engine(record, directory, windows_host, announce):
    directory.mkdir(parents=True, exist_ok=True)
    path = directory/"gem5.opt"
    if not path.is_file() or file_digest(path) != record["binary_sha256"]:
        archive = asset(record)
        with tempfile.TemporaryDirectory(dir=directory) as tmp:
            stage = Path(tmp)/"gem5.opt"
            with gzip.open(archive, "rb") as src, stage.open("wb") as dst:
                shutil.copyfileobj(src, dst, 1024 * 1024)
            if file_digest(stage) != record["binary_sha256"]:
                raise ValueError(tr("بررسی صحت فایل اجرایی gem5 ناموفق بود."))
            stage.chmod(0o755)
            stage.replace(path)
    found = discover(path)
    if not found["ready"] and shutil.which("ldd"):
        check = subprocess.run(["ldd", str(path)], capture_output=True, text=True)
        try:
            ubuntu = dict(line.split("=", 1) for line in Path("/etc/os-release").read_text().splitlines() if "=" in line)
        except OSError:
            ubuntu = {}
        if ("not found" in check.stdout and ubuntu.get("ID", "").strip('"') == "ubuntu"
                and ubuntu.get("VERSION_ID", "").strip('"') == "24.04"):
            packages(ARM_RUNTIME, 43, windows_host, announce)
            found = discover(path)
    return found


def source_tree(record, directory):
    if directory.is_dir() and (directory/".classroom-source").read_text().strip() == record["sha256"]:
        return directory
    archive = asset(record)
    directory.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=directory.parent) as tmp:
        stage = Path(tmp)/"source"
        stage.mkdir()
        with tarfile.open(archive, "r:gz") as tar:
            for member in tar:
                if not (member.isdir() or member.isfile()) or not (stage/member.name).resolve().is_relative_to(stage):
                    raise ValueError(tr("مسیر نامعتبر در آرشیو منبع شبیه‌ساز"))
                tar.extract(member, stage, numeric_owner=False)
        (stage/".classroom-source").write_text(record["sha256"] + "\n")
        stage.rename(directory)
    return directory


def source_engine(record, home, windows_host, announce):
    include = sysconfig.get_path("include")
    if (not all(shutil.which(x) for x in ("g++", "scons", "m4", "python3-config")) or
            not (Path(include)/"Python.h").exists() or not Path("/usr/include/zlib.h").exists()):
        packages(BUILD_PACKAGES, 42, windows_host, announce)
    tree = source_tree(record, home/"build"/("gem5-" + record["sha256"][:16]))
    log_path = home/"build.log"
    if shutil.disk_usage(tree).free < 8 * 1024 ** 3 and not (tree/"build/RISCV").exists():
        raise ValueError(tr("برای ساخت محلی gem5 دست‌کم ۸ گیگابایت فضای آزاد در پوشهٔ نصب لازم است."))
    target = "build/RISCV/gem5.opt"
    mem = Path("/proc/meminfo").read_text().split("MemTotal:", 1)[1].split()[0]
    jobs = min(max(int(mem) // (3 * 1024 ** 2), 1), os.cpu_count() or 1, 4)
    announce("install", tr("ساخت gem5 برای این پردازنده"), tr("ساخت نخست زمان‌بر است. اجرای دوباره، ساخت را ادامه می‌دهد. ") + str(log_path))
    def compile_target(workers, log):
        proc = subprocess.Popen(["scons", "--no-colors", "--limit-ld-memory-usage", "-j", str(workers), target],
                                cwd=tree, stdin=subprocess.DEVNULL,
                                stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, errors="replace", bufsize=1)
        last = time.monotonic()
        try:
            for line in proc.stdout:
                log.write(line)
                log.flush()
                if time.monotonic() - last >= 12:
                    announce("install", tr("در حال ساخت gem5"), line.strip()[-180:])
                    last = time.monotonic()
            return proc.wait()
        finally:
            proc.stdout.close()
            if proc.poll() is None:
                proc.terminate()
                proc.wait()
    with log_path.open("a", encoding="utf-8") as log:
        code = compile_target(jobs, log)
        if code and jobs > 1:
            with log_path.open("rb") as history:
                history.seek(max(0, log_path.stat().st_size - 32768))
                tail = history.read().lower()
            if b"killed" in tail or b"out of memory" in tail:
                announce("install", tr("ادامهٔ ساخت با مصرف حافظهٔ کمتر"), str(log_path))
                code = compile_target(1, log)
    if code:
        raise RuntimeError(tr("ساخت gem5 کامل نشد. جزئیات در ") + str(log_path))
    return discover(tree/target)


def ensure_engine(home, explicit, windows_host, announce):
    announce("detect", tr("جست‌وجوی gem5"), tr("نسخهٔ شبیه‌ساز و پشتیبانی RISC-V بررسی می‌شود."))
    engine = installed(home, explicit)
    if engine["ready"]:
        announce("detect", tr("gem5 نصب‌شده پیدا شد"), engine["path"])
        return engine
    return install_engine(home, windows_host, announce)


def install_engine(home, windows_host, announce):
    if not (ASSETS/"manifest.json").is_file():
        raise NeedEngine(tr("یک ساخت RISC-V یا ALL از gem5 نسخهٔ ۲۶ یا جدیدتر را معرفی کنید. اگر gem5 نصب نیست، بستهٔ نصب کامل را اجرا کنید."))
    engine = {"ready": False}
    manifest = load(ASSETS/"manifest.json")
    if manifest["revision"] != REVISION or manifest["version"] != VERSION:
        raise ValueError(tr("نسخهٔ موتور با این ویزارد سازگار نیست."))
    machine = platform.machine().lower()
    record = manifest["binaries"].get(machine)
    if record:
        announce("install", tr("نصب نسخهٔ آمادهٔ gem5"), tr("فایل اجرایی همراه بسته بررسی و برای همین کاربر نصب می‌شود."))
        engine = native_engine(record, home/"engines"/VERSION/machine, windows_host, announce)
    if not engine["ready"]:
        engine = source_engine(manifest["source"], home, windows_host, announce)
    if not engine["ready"] or engine["version"] != VERSION:
        raise ValueError(engine.get("error", tr("نسخهٔ نصب‌شده با نسخهٔ بسته مطابقت ندارد")))
    return engine

