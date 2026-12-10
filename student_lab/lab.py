#!/usr/bin/env python3
"""Offline gem5 classroom. Run without arguments to open the Persian lab."""
from i18n import english, language, LANGUAGES, saved_message, set_language, using_language, tr
import argparse
import json
import mimetypes
import os
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import webbrowser
from http import HTTPStatus
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import parse_qs, urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

from architecture import ARCHITECTURE_VERSION, default_field, measured, scene
from catalog import CPU_MODELS, FIELDS, LESSONS, expand, value_label
from measure import METRICS
from processors import SUGGESTED, SUGGESTIONS, available, library, normalize, save, verify
from runner import DEFAULT_OUTPUT, ROOT, RUN_ID, discover, dump, history, load, new_run, read_result, recorded_counters, run_experiment, status

WEB_FILES = {**{"/"+name:name for name in ("coherence.js", "internals.js", "topology.js", "plots.js", "chart-studio.js", "run-progress.js", "study.css", "learning-tour.js", "learning-tour.css")},
             "/": "index.html", "/app.js": "app.js", "/style.css": "style.css", "/architecture.js": "architecture.js", "/processors.js": "processors.js", "/processors.css": "processors.css", "/comparison.js": "comparison.js", "/locale.js": "locale.js",
             "/Shabnam-400.woff2": "Shabnam-400.woff2", "/Shabnam-700.woff2": "Shabnam-700.woff2"}
FILE_PATTERN = re.compile(r"(?:experiment\.json|result\.json|report\.pdf|measurements\.csv|chart-[a-z_0-9]+\.svg|"
                          r"case-[0-9]{3}/(?:energy/)?(?:stats\.txt|config\.ini|config\.json|case\.json|run\.log|protocol\.trace\.gz|worker-[0-3]\.txt|core[0-3]\.bin|release\.flag|work_manifest\.csv))")


class Classroom:
    def __init__(self, output, engine):
        self.output, self.engine = output, engine
        self.engine_language = language()
        self.lock = threading.Lock()
        self.thread, self.active = None, None
        self.stop = threading.Event()
        self.report_cache = tempfile.TemporaryDirectory(prefix="gem5-illustrated-reports-")
        self.report_lock = threading.Lock()

    def engine_info(self):
        if self.engine.get("ready"):
            return self.engine
        parts = []
        for part in self.engine["error"].split(" | "):
            path, separator, message = part.rpartition(" — ")
            parts.append(path + separator + saved_message(message, self.engine_language))
        return {**self.engine, "error": " | ".join(parts)}

    def artifact_path(self, directory, name):
        original = directory / name
        if name != "report.pdf" and not name.startswith("chart-"):
            return original
        from report import chart_svg, localized_result, write_pdf
        result = read_result(directory)
        metric = name[6:-4] if name.startswith("chart-") else None
        if metric is not None:
            known = metric in METRICS or metric in result.get("metric_definitions", {})
            recorded = any(metric in row["metrics"] for row in result["rows"])
            primary = LESSONS[result["experiment"]["lesson"]]["metrics"]
            if not known or not (recorded or metric in primary or metric in result.get("metric_definitions", {})):
                raise FileNotFoundError()
        if (result.get("architecture_version") == ARCHITECTURE_VERSION and
                result.get("language", "fa") == language() and original.is_file()):
            return original
        cached = Path(self.report_cache.name) / directory.name / language() / name
        with self.report_lock:
            if not cached.exists():
                cached.parent.mkdir(parents=True, exist_ok=True)
                stage = cached.with_suffix(".tmp")
                data = localized_result(result)
                if metric is None:
                    write_pdf(stage, data, directory)
                else:
                    chart_svg(stage, data, metric)
                stage.replace(cached)
        return cached

    def find_engine(self, data):
        if not isinstance(data, dict) or set(data) != {"path"} or not isinstance(data["path"], str):
            raise ValueError(tr("مسیر نصب را به‌صورت متن وارد کنید"))
        path = data["path"].strip()
        if path:
            candidate = Path(path).expanduser()
            if not candidate.is_absolute() or not (candidate.is_dir() or (
                candidate.is_file() and candidate.name in ("gem5", "gem5.opt", "gem5.fast", "gem5.debug"))):
                raise ValueError(tr("مسیر کامل پوشهٔ ساخت یا فایل اجرایی gem5 را در لینوکس وارد کنید"))
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise RuntimeError(tr("انتخاب نصب پس از پایان اجرای فعال ممکن است"))
            engine = discover(path or None)
            if not engine["ready"]:
                raise ValueError(engine["error"])
            self.output.mkdir(parents=True, exist_ok=True)
            dump(self.output/".gem5-location.json", {"path": engine["path"]})
            self.engine = engine
            return engine

    def start(self, doc):
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise RuntimeError(tr("یک آزمایش در حال اجراست. پس از پایان آن دوباره اجرا کنید."))
            prepared = new_run(self.output, doc, self.engine_info())
            self.active = prepared[3]["id"]
            self.stop = threading.Event()
            self.thread = threading.Thread(target=run_experiment, args=(prepared, self.stop))
            self.thread.start()
            return self.active

    def cancel(self, run_id):
        with self.lock:
            if self.active != run_id or not self.thread or not self.thread.is_alive():
                raise ValueError(tr("این اجرا در این نشست فعال نیست"))
            self.stop.set()


class Handler(BaseHTTPRequestHandler):
    server_version = "gem5-classroom"

    def log_message(self, fmt, *args):
        pass

    @property
    def app(self):
        return self.server.app

    def headers_for(self, code, typ, size, download=None):
        self.send_response(code)
        self.send_header("Content-Type", typ)
        self.send_header("Content-Length", str(size))
        self.send_header("Cache-Control", "no-store")
        self.send_header("X-Content-Type-Options", "nosniff")
        self.send_header("Referrer-Policy", "no-referrer")
        self.send_header("Content-Security-Policy", "default-src 'self'; style-src 'self'; img-src 'self' data:; object-src 'none'; frame-ancestors 'none'; base-uri 'none'")
        if download:
            self.send_header("Content-Disposition", f'attachment; filename="{download}"')
        self.end_headers()

    def reply(self, obj, code=200, filename=None):
        data = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode()
        self.headers_for(code, "application/json; charset=utf-8", len(data), filename)
        self.wfile.write(data)

    def send_path(self, path, download=False):
        if not path.is_file():
            raise FileNotFoundError()
        typ = mimetypes.guess_type(path.name)[0] or "application/octet-stream"
        if path.suffix in (".ini", ".log"):
            typ = "text/plain"
        with path.open("rb") as f:
            self.headers_for(200, typ, os.fstat(f.fileno()).st_size, path.name if download else None)
            shutil.copyfileobj(f, self.wfile)

    def bundle(self, directory):
        from report import localized_result
        state = status(directory)
        with tempfile.TemporaryFile() as f:
            with ZipFile(f, "w", ZIP_DEFLATED, compresslevel=4) as archive:
                for path in sorted(directory.rglob("*")):
                    name = path.relative_to(directory).as_posix()
                    if path.is_file() and (name == "status.json" or FILE_PATTERN.fullmatch(name)):
                        if name == "status.json":
                            archive.writestr(name, json.dumps(state, ensure_ascii=False))
                        elif state["status"] != "complete":
                            archive.write(path, name)
                        elif name == "result.json":
                            archive.writestr(name, json.dumps(localized_result(read_result(directory)), ensure_ascii=False))
                        else:
                            archive.write(self.app.artifact_path(directory, name), name)
            size = f.tell()
            f.seek(0)
            self.headers_for(200, "application/zip", size, directory.name+".zip")
            shutil.copyfileobj(f, self.wfile)

    def handle_api(self, post):
        port = self.server.server_port
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        host = self.headers.get("Host", "")
        if host not in hosts or (post and self.headers.get("Origin") not in (None, "http://"+host)):
            self.reply({"error":tr("نشانی مبدأ معتبر نیست")}, 403)
            return
        path = urlsplit(self.path).path
        if post:
            if self.headers.get_content_type() != "application/json":
                self.reply({"error":tr("این درخواست به JSON نیاز دارد")}, 415)
                return
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 65536:
                raise ValueError(tr("اندازهٔ درخواست نامعتبر است"))
            data = json.loads(self.rfile.read(size))
            if path == "/api/processor-check":
                profile = normalize(data)
                verify(profile, available(self.app.engine))
                return self.reply(profile)
            if path == "/api/processors":
                return self.reply(save(self.app.output, self.app.engine, data), 201)
            if path == "/api/architecture":
                if not isinstance(data, dict):
                    raise ValueError(tr("ورودی نمای معماری باید یک شیء باشد."))
                doc, cases = expand(data.get("experiment"), library(self.app.output))
                field = data.get("field") or default_field(doc)
                index = data.get("case", 1)
                if field not in LESSONS[doc["lesson"]]["fields"] or type(index) is not int or not 1 <= index <= len(cases):
                    raise ValueError(tr("بخش یا حالت انتخاب‌شده معتبر نیست."))
                labels = [" · ".join(FIELDS[k]["label"]+" "+(p.get("processor_name") if k=="cpu" and "processor_name" in p else value_label(k,p[k])) for k in doc["sweep"]) for p in cases]
                return self.reply(dict(scene=scene(doc["lesson"],cases[index-1],field), cases=labels, case=index))
            arch = re.fullmatch(r"/api/runs/([^/]+)/architecture", path)
            if arch and RUN_ID.fullmatch(arch[1]) and isinstance(data, dict):
                result = read_result(self.app.output/arch[1])
                from report import localized_result
                return self.reply(measured(localized_result(result), data.get("field"), data.get("case"), self.app.output/arch[1]))
            if path == "/api/engine":
                return self.reply(self.app.find_engine(data))
            if path == "/api/run":
                return self.reply({"id": self.app.start(data)}, 202)
            if path == "/api/validate":
                normalized, cases = expand(data, library(self.app.output))
                return self.reply(dict(experiment=normalized, count=len(cases)))
            match = re.fullmatch(r"/api/runs/([^/]+)/cancel", path)
            if match and RUN_ID.fullmatch(match[1]):
                self.app.cancel(match[1])
                return self.reply({"ok": True})
        elif path == "/api/health":
            return self.reply(dict(app="gem5-classroom", instance=os.environ.get("GEM5_CLASSROOM_INSTANCE"),
                                   output=str(self.app.output), engine=self.app.engine.get("path")))
        elif path == "/api/processor-stats":
            cls = parse_qs(urlsplit(self.path).query).get("class", [""])[0]
            return self.reply(recorded_counters(self.app.output, self.app.engine, cls))
        elif path == "/api/processor-classes":
            return self.reply(dict(classes=available(self.app.engine), suggestions=SUGGESTED, counters=dict(SUGGESTIONS)))
        elif path == "/api/info":
            return self.reply(dict(engine=self.app.engine_info(), fields=dict(FIELDS), lessons=dict(LESSONS), metrics=dict(METRICS), processors=dict(CPU_MODELS), processor_library=library(self.app.output), architecture_version=ARCHITECTURE_VERSION))
        elif path == "/api/runs":
            return self.reply(history(self.app.output))
        elif path == "/translations.js":
            data = ("globalThis.englishMessages = " + json.dumps(english(), ensure_ascii=True) + ";").encode()
            self.headers_for(200, "application/javascript; charset=utf-8", len(data))
            return self.wfile.write(data)
        elif path in WEB_FILES:
            return self.send_path(ROOT/"web"/WEB_FILES[path])
        else:
            parts = path.strip("/").split("/")
            if len(parts) >= 3 and parts[:2] == ["api", "runs"] and RUN_ID.fullmatch(parts[2]):
                directory = self.app.output / parts[2]
                if not (directory/"status.json").is_file():
                    raise FileNotFoundError()
                if len(parts) == 3:
                    state = status(directory)
                    from report import localized_result
                    result = localized_result(read_result(directory)) if state["status"] == "complete" else None
                    experiment = result["experiment"] if result else load(directory/"experiment.json")
                    return self.reply(dict(state=state, experiment=experiment, result=result))
                if parts[3:] == ["bundle.zip"]:
                    return self.bundle(directory)
                if parts[3] == "files":
                    name = "/".join(parts[4:])
                    if FILE_PATTERN.fullmatch(name):
                        download = "download" in parse_qs(urlsplit(self.path).query, keep_blank_values=True)
                        if name == "result.json":
                            from report import localized_result
                            return self.reply(localized_result(read_result(directory)), filename=name if download else None)
                        return self.send_path(self.app.artifact_path(directory, name), download=download)
        raise FileNotFoundError()

    def dispatch(self, post):
        query = parse_qs(urlsplit(self.path).query)
        code = query.get("lang", [self.headers.get("X-Lab-Language", "fa")])[0]
        with using_language(code if code in LANGUAGES else "fa"):
            self.dispatch_in_language(post)

    def dispatch_in_language(self, post):
        try:
            self.handle_api(post)
        except (BrokenPipeError, ConnectionResetError):
            return
        except FileNotFoundError:
            self.reply({"error":tr("فایل یا اجرا پیدا نشد")}, HTTPStatus.NOT_FOUND)
        except (ValueError, UnicodeError) as e:
            self.reply({"error": str(e)}, HTTPStatus.BAD_REQUEST)
        except RuntimeError as e:
            self.reply({"error": str(e)}, HTTPStatus.CONFLICT)
        except OSError as e:
            self.reply({"error": str(e)}, HTTPStatus.INTERNAL_SERVER_ERROR)

    def do_GET(self):
        self.dispatch(False)

    def do_POST(self):
        self.dispatch(True)


def open_page(url):
    try:
        if os.environ.get("WSL_DISTRO_NAME") and shutil.which("explorer.exe"):
            subprocess.Popen(["explorer.exe", url], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        else:
            webbrowser.open(url)
    except OSError:
        pass  # The listening URL has already been printed for manual use.


def serve(args, engine):
    try:
        server = ThreadingHTTPServer(("127.0.0.1", args.port if args.port is not None else 8765), Handler)
    except OSError:
        if args.port is not None:
            raise
        server = ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    server.app = Classroom(args.output.resolve(), engine)
    url = f"http://127.0.0.1:{server.server_port}/"
    ready_file = os.environ.get("GEM5_CLASSROOM_READY_FILE")
    if ready_file:
        dump(Path(ready_file), dict(instance=os.environ["GEM5_CLASSROOM_INSTANCE"], url=url, pid=os.getpid()))
    if language() == "en":
        url += "?lang=en"
    print(url, flush=True)
    if not args.no_browser:
        open_page(url)
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        pass
    finally:
        server.server_close()
        server.app.stop.set()
        if server.app.thread:
            server.app.thread.join()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    subs = parser.add_subparsers(dest="action", required=True)
    common = argparse.ArgumentParser(add_help=False)
    common.add_argument("--gem5", help="Path to a gem5 executable or source/build directory")
    common.add_argument("--output", type=Path, default=DEFAULT_OUTPUT, help="Local run history directory")
    common.add_argument("--lang", choices=LANGUAGES, default=os.environ.get("GEM5_LAB_LANG", "fa"))
    ui = subs.add_parser("serve", parents=[common])
    ui.add_argument("--port", type=int)
    ui.add_argument("--no-browser", action="store_true")
    run = subs.add_parser("run", parents=[common])
    run.add_argument("json_file", type=Path)
    subs.add_parser("doctor", parents=[common])
    example = subs.add_parser("template")
    example.add_argument("--lang", choices=LANGUAGES, default=os.environ.get("GEM5_LAB_LANG", "fa"))
    example.add_argument("model", choices=LESSONS)
    args = parser.parse_args(sys.argv[1:] or ["serve"])
    set_language(args.lang)
    if args.action == "template":
        print(json.dumps(LESSONS[args.model]["template"], ensure_ascii=False, indent=2))
        return 0
    selected = args.gem5 or os.environ.get("GEM5_BIN")
    saved = args.output / ".gem5-location.json"
    engine = None
    if not selected and not os.environ.get("GEM5_ROOT") and saved.is_file():
        try:
            path = load(saved)["path"]
            if isinstance(path, str) and Path(path).is_file():
                engine = discover(path)
        except (ValueError, KeyError, TypeError, OSError):
            pass
    if not engine or not engine["ready"]:
        engine = discover(selected)
    if args.action == "doctor":
        print(json.dumps(engine, ensure_ascii=False, indent=2))
        return 0 if engine["ready"] else 1
    if args.action == "serve":
        serve(args, engine)
        return 0
    prepared = new_run(args.output.resolve(), load(args.json_file), engine)
    state = run_experiment(prepared)
    print(prepared[0])
    print(state["message"])
    return 0 if state["status"] == "complete" else 1


if __name__ == "__main__":
    try:
        raise SystemExit(main())
    except (OSError, ValueError) as exc:
        sys.exit(str(exc))

