#!/usr/bin/env python3
"""Student setup wizard, shared by the Windows installer and Linux launcher."""
from i18n import language, LANGUAGES, set_language, tr
import argparse
import fcntl
import hashlib
import json
import os
import re
import subprocess
import sys
import tempfile
import time
import uuid
from pathlib import Path
from urllib.error import URLError
from urllib.request import ProxyHandler, build_opener

from catalog import LESSONS
from engine_setup import ASSETS, HostPackages, NeedEngine, ensure_engine, install_engine
from install_release import data_home, file_digest
from lab import open_page
from runner import ROOT, dump, load, new_run, run_experiment


CHECKS = (("hello", "اجرای برنامهٔ Hello روی RISC-V"), ("cache", "خواندن و نوشتن با کش L1"),
          ("commit", "اجرای پایپ‌لاین خارج از ترتیب O3"))
URL_FORMAT = re.compile(r"http://127\.0\.0\.1:[1-9][0-9]{0,4}/")
LOCAL_HTTP = build_opener(ProxyHandler({}))


def read_record(path):
    try:
        data = load(path)
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def fingerprint(engine):
    info = Path(engine["path"]).stat()
    app = hashlib.sha256()
    for path in sorted([*ROOT.glob("*.py"), *ROOT.glob("bin/*"), *ROOT.glob("web/*"), *ROOT.glob("assets/**/*"),
                        *ROOT.glob("course/*.py")]):
        if path.is_file():
            app.update(str(path.relative_to(ROOT)).encode())
            app.update(file_digest(path).encode())
    return [engine["path"], engine["version"], info.st_dev, info.st_ino, info.st_size, info.st_mtime_ns, app.hexdigest()]


def check_output(directory, key):
    result = load(directory/"result.json")
    metrics = result["rows"][0]["metrics"]
    if result["experiment"]["lesson"] != key or metrics["instructions"] <= 0 or metrics["cycles"] <= 0:
        raise ValueError(tr("خروجی شبیه‌سازی معتبر نیست."))
    if (key == "cache" and metrics["l1d_misses"] <= 0) or (key == "commit" and metrics["ipc"] <= 0):
        raise ValueError(tr("شاخص مورد انتظار تست ثبت نشد."))
    with (directory/"report.pdf").open("rb") as pdf:
        if pdf.read(5) != b"%PDF-":
            raise ValueError(tr("گزارش PDF ساخته نشد."))
    if not any(directory.glob("chart-*.svg")) or not (directory/"case-001/stats.txt").stat().st_size:
        raise ValueError(tr("نمودار یا آمار خام ساخته نشد."))
    return {"lesson": key, "run": directory.name, "instructions": metrics["instructions"], "cycles": metrics["cycles"]}


def validate(home, engine, identity, force, announce):
    receipt = home/"verified.json"
    old = read_record(receipt)
    if not force and old.get("fingerprint") == identity:
        try:
            checks = old["checks"]
            if len(checks) == len(CHECKS) and all(check_output(home/"checks"/item["run"], key) == item
                    for (key, _), item in zip(CHECKS, checks)):
                announce("checked", tr("این نصب قبلاً هر سه تست را گذرانده است"), tr("نسخهٔ موتور، بسته و خروجی تست‌ها دوباره بررسی شد."))
                return
        except (OSError, ValueError, KeyError, TypeError, IndexError):
            pass
    receipt.unlink(missing_ok=True)
    evidence = []
    for i, (key, label) in enumerate(CHECKS, 1):
        announce("test", tr(label), tr("تست {0} از {1}").format(i, len(CHECKS)), i)
        doc = dict(LESSONS[key]["template"], sweep={})
        if key == "cache":
            doc["parameters"] = dict(doc["parameters"], data_kib=64, passes=1, l1d_kib=8, prefetch="none")
        elif key == "commit":
            doc["parameters"] = dict(doc["parameters"], data_kib=8, passes=1)
        run = new_run(home/"checks", doc, engine)
        status = run_experiment(run)
        if status["status"] != "complete":
            raise RuntimeError(tr(label) + " — " + status["message"] + "\n" + str(run[0]))
        evidence.append(check_output(run[0], key))
        announce("passed", tr(label), tr("خروجی برنامه، آمار، نمودار و PDF تأیید شد."), i)
    dump(receipt, dict(fingerprint=identity, checks=evidence, checked_at=int(time.time())))


def healthy(record, identity, output):
    url = record.get("url", "")
    if (not isinstance(url, str) or not URL_FORMAT.fullmatch(url) or record.get("fingerprint") != identity
            or not record.get("instance")):
        return False
    try:
        with LOCAL_HTTP.open(url + "api/health", timeout=1) as response:
            data = json.loads(response.read(4096))
        return (isinstance(data, dict) and data.get("app") == "gem5-classroom" and data.get("instance") == record["instance"]
                and data.get("output") == str(output) and data.get("engine") == identity[0])
    except (OSError, ValueError, URLError):
        return False


def launch(home, engine, identity, new_port=False):
    active = home/"server.json"
    output = home/"runs"
    old = read_record(active)
    if not new_port and healthy(old, identity, output):
        return old
    output.mkdir(exist_ok=True)
    instance = uuid.uuid4().hex
    with tempfile.TemporaryDirectory(dir=home) as tmp:
        ready = Path(tmp)/"ready.json"
        log_path = home/"server.log"
        with log_path.open("ab") as log:
            process = subprocess.Popen([sys.executable, "-B", str(ROOT/"lab.py"), "serve", "--no-browser",
                                        "--gem5", engine["path"], "--output", str(output), *(["--port", "0"] if new_port else [])],
                                       stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                       start_new_session=True, cwd=home, env={**os.environ,
                                       "GEM5_CLASSROOM_INSTANCE": instance, "GEM5_CLASSROOM_READY_FILE": str(ready)})
        try:
            for _ in range(160):
                if process.poll() is not None:
                    break
                record = read_record(ready)
                record.update(fingerprint=identity)
                if healthy(record, identity, output):
                    dump(active, record)
                    return record
                time.sleep(0.1)
            raise RuntimeError(tr("سرور آزمایشگاه پاسخ نداد. گزارش اجرا در ") + str(log_path))
        except BaseException:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
            raise


def linux_shortcut(home):
    # A custom data home is also used for portable or institution-managed installs.
    if os.environ.get("GEM5_LAB_HOME"):
        return
    apps = home.parent/"applications"
    apps.mkdir(parents=True, exist_ok=True)
    path = str(ROOT/"start-lab.sh")
    for ch in ('\\', '"', '`', '$'):
        path = path.replace(ch, '\\' + ch)
    path = path.replace('\\', '\\\\').replace('%', '%%')
    contents = ('[Desktop Entry]\nType=Application\nName=gem5 Classroom\nName[fa]=آزمایشگاه gem5\n'
                'Comment=Computer architecture lab\nComment[fa]=آزمایشگاه معماری کامپیوتر\nTerminal=true\nCategories=Education;Science;\n'
                'Exec=/bin/sh "' + path + '"\nIcon=applications-science\n')
    entry = apps/"gem5-classroom.desktop"
    tmp = entry.with_suffix(".tmp")
    tmp.write_text(contents, encoding="utf-8")
    tmp.replace(entry)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--windows-host", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--new-port", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--events", action="store_true", help=argparse.SUPPRESS)
    parser.add_argument("--retest", action="store_true", help="Repeat all three simulations")
    parser.add_argument("--no-browser", action="store_true", help="Print the local address")
    parser.add_argument("--check-only", action="store_true", help="Verify setup without starting a server")
    parser.add_argument("--gem5", help="Use this existing gem5 executable")
    parser.add_argument("--lang", choices=LANGUAGES, default=os.environ.get("GEM5_LAB_LANG", "fa"))
    args = parser.parse_args()
    set_language(args.lang)
    def announce(step, title, detail="", number=0, instance=None):
        if args.events:
            print("@gem5 " + json.dumps(dict(step=step, title=title, detail=detail, number=number, instance=instance)), flush=True)
        else:
            print(title + ("\n  " + detail if detail else ""), flush=True)
    home = data_home()
    home.mkdir(parents=True, exist_ok=True)
    try:
        with (home/".setup.lock").open("a") as lock:
            try:
                fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
            except BlockingIOError:
                announce("wait", tr("یک راه‌اندازی دیگر در حال اجراست"), tr("پس از پایان آن، همین نصب بررسی می‌شود."))
                fcntl.flock(lock, fcntl.LOCK_EX)
            selection = args.gem5
            while True:
                try:
                    engine = ensure_engine(home, selection, args.windows_host, announce)
                    break
                except NeedEngine as exc:
                    announce("engine", tr("مسیر نصب gem5 لازم است"), str(exc))
                    if args.windows_host or not sys.stdin.isatty():
                        return 44
                    selection = input(tr("مسیر کامل gem5 در لینوکس (Enter برای خروج): ")).strip()
                    if not selection:
                        return 44
            identity = fingerprint(engine)
            try:
                validate(home, engine, identity, args.retest, announce)
            except RuntimeError as err:
                managed = Path(engine["path"]).is_relative_to(home)
                if selection or os.environ.get("GEM5_BIN") or managed or not (ASSETS/"manifest.json").exists():
                    raise
                announce("install", tr("تست نسخهٔ موجود ناموفق بود. نصب نسخهٔ دوره آغاز شد"), str(err))
                engine = install_engine(home, args.windows_host, announce)
                identity = fingerprint(engine)
                validate(home, engine, identity, True, announce)
            dump(home/"engine-location.json", {"path": engine["path"], "version": engine["version"]})
            if args.check_only:
                announce("verified", tr("هر سه تست نصب تأیید شد"), str(home/"verified.json"))
                return 0
            announce("launch", tr("اتصال به آزمایشگاه محلی"))
            server = launch(home, engine, identity, args.new_port)
            if not args.windows_host:
                try:
                    linux_shortcut(home)
                except OSError as exc:
                    announce("note", tr("ثبت میانبر ممکن نشد"), str(exc))
            public_url = server["url"] + ("?lang=en" if language() == "en" else "?lang=fa")
            announce("ready", tr("آزمایشگاه آماده است"), server["url"] if args.windows_host else public_url, instance=server["instance"])
        if not args.no_browser and not args.windows_host:
            open_page(public_url)
        return 0
    except HostPackages as needed:
        return needed.code
    except (OSError, ValueError, RuntimeError, subprocess.SubprocessError) as exc:
        announce("error", tr("راه‌اندازی کامل نشد"), str(exc))
        return 1


if __name__ == "__main__":
    raise SystemExit(main())

