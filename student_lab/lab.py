#!/usr/bin/env python3
"""Offline gem5 classroom. Run without arguments to open the Persian lab."""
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
from urllib.parse import urlsplit
from zipfile import ZIP_DEFLATED, ZipFile

from catalog import FIELDS, LESSONS, expand
from measure import METRICS
from runner import DEFAULT_OUTPUT, ROOT, RUN_ID, discover, dump, history, load, new_run, run_experiment, status

WEB_FILES = {"/": "index.html", "/app.js": "app.js", "/style.css": "style.css",
             "/Shabnam-400.woff2": "Shabnam-400.woff2", "/Shabnam-700.woff2": "Shabnam-700.woff2"}
FILE_PATTERN = re.compile(r"(?:experiment\.json|result\.json|report\.pdf|measurements\.csv|chart-[a-z_0-9]+\.svg|"
                          r"case-[0-9]{3}/(?:energy/)?(?:stats\.txt|config\.ini|config\.json|case\.json|run\.log|worker-[0-3]\.txt|core[0-3]\.bin|release\.flag|work_manifest\.csv))")


class Classroom:
    def __init__(self, output, engine):
        self.output, self.engine = output, engine
        self.lock = threading.Lock()
        self.thread, self.active = None, None
        self.stop = threading.Event()

    def find_engine(self, data):
        if not isinstance(data, dict) or set(data) != {"path"} or not isinstance(data["path"], str):
            raise ValueError("مسیر نصب را به‌صورت متن وارد کنید")
        path = data["path"].strip()
        if path:
            candidate = Path(path).expanduser()
            if not candidate.is_absolute() or not (candidate.is_dir() or (
                candidate.is_file() and candidate.name in ("gem5", "gem5.opt", "gem5.fast", "gem5.debug"))):
                raise ValueError("مسیر کامل پوشهٔ ساخت یا فایل اجرایی gem5 را در لینوکس وارد کنید")
        with self.lock:
            if self.thread and self.thread.is_alive():
                raise RuntimeError("انتخاب نصب پس از پایان اجرای فعال ممکن است")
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
                raise RuntimeError("یک آزمایش در حال اجراست. پس از پایان آن دوباره اجرا کنید.")
            prepared = new_run(self.output, doc, self.engine)
            self.active = prepared[3]["id"]
            self.stop = threading.Event()
            self.thread = threading.Thread(target=run_experiment, args=(prepared, self.stop))
            self.thread.start()
            return self.active

    def cancel(self, run_id):
        with self.lock:
            if self.active != run_id or not self.thread or not self.thread.is_alive():
                raise ValueError("این اجرا در این نشست فعال نیست")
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

    def reply(self, obj, code=200):
        data = json.dumps(obj, ensure_ascii=False, allow_nan=False).encode()
        self.headers_for(code, "application/json; charset=utf-8", len(data))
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
        with tempfile.TemporaryFile() as f:
            with ZipFile(f, "w", ZIP_DEFLATED, compresslevel=4) as archive:
                for path in sorted(directory.rglob("*")):
                    name = path.relative_to(directory).as_posix()
                    if path.is_file() and (name == "status.json" or FILE_PATTERN.fullmatch(name)):
                        archive.write(path, name)
            size = f.tell()
            f.seek(0)
            self.headers_for(200, "application/zip", size, directory.name+".zip")
            shutil.copyfileobj(f, self.wfile)

    def handle_api(self, post):
        port = self.server.server_port
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        host = self.headers.get("Host", "")
        if host not in hosts or (post and self.headers.get("Origin") not in (None, "http://"+host)):
            self.reply({"error":"نشانی مبدأ معتبر نیست"}, 403)
            return
        path = urlsplit(self.path).path
        if post:
            if self.headers.get_content_type() != "application/json":
                self.reply({"error":"این درخواست به JSON نیاز دارد"}, 415)
                return
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= 65536:
                raise ValueError("اندازهٔ درخواست نامعتبر است")
            data = json.loads(self.rfile.read(size))
            if path == "/api/engine":
                return self.reply(self.app.find_engine(data))
            if path == "/api/run":
                return self.reply({"id": self.app.start(data)}, 202)
            if path == "/api/validate":
                normalized, cases = expand(data)
                return self.reply(dict(experiment=normalized, count=len(cases)))
            match = re.fullmatch(r"/api/runs/([^/]+)/cancel", path)
            if match and RUN_ID.fullmatch(match[1]):
                self.app.cancel(match[1])
                return self.reply({"ok": True})
        elif path == "/api/health":
            return self.reply(dict(app="gem5-classroom", instance=os.environ.get("GEM5_CLASSROOM_INSTANCE"),
                                   output=str(self.app.output), engine=self.app.engine.get("path")))
        elif path == "/api/info":
            return self.reply(dict(engine=self.app.engine, fields=FIELDS, lessons=LESSONS, metrics=METRICS))
        elif path == "/api/runs":
            return self.reply(history(self.app.output))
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
                    result = load(directory/"result.json") if state["status"] == "complete" else None
                    return self.reply(dict(state=state, experiment=load(directory/"experiment.json"), result=result))
                if parts[3:] == ["bundle.zip"]:
                    return self.bundle(directory)
                if parts[3] == "files":
                    name = "/".join(parts[4:])
                    if FILE_PATTERN.fullmatch(name):
                        return self.send_path(directory/name, download=urlsplit(self.path).query=="download")
        raise FileNotFoundError()

    def dispatch(self, post):
        try:
            self.handle_api(post)
        except (BrokenPipeError, ConnectionResetError):
            return
        except FileNotFoundError:
            self.reply({"error":"فایل یا اجرا پیدا نشد"}, HTTPStatus.NOT_FOUND)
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
    ui = subs.add_parser("serve", parents=[common])
    ui.add_argument("--port", type=int)
    ui.add_argument("--no-browser", action="store_true")
    run = subs.add_parser("run", parents=[common])
    run.add_argument("json_file", type=Path)
    subs.add_parser("doctor", parents=[common])
    example = subs.add_parser("template")
    example.add_argument("model", choices=LESSONS)
    args = parser.parse_args(sys.argv[1:] or ["serve"])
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

