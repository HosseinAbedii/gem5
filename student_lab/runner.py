"""Simulator discovery, repeatable runs and a persistent per-student history."""
from i18n import language, saved_message, using_language, tr
import fcntl
import hashlib
import json
import os
import re
import shutil
import subprocess
import tempfile
import threading
import time
import uuid
from collections import deque
from datetime import datetime, timezone
from itertools import chain
from pathlib import Path

from catalog import BINARIES, LESSONS, expand
from processors import STAT_NAME, available, library, metric_definitions, verify
from measure import energy_metrics, measured_core_activity, parallel_comparisons, read_case, stats_blocks

ROOT = Path(__file__).resolve().parent
RUN_ID = re.compile(r"[0-9]{8}-[0-9]{6}-[a-f0-9]{8}")
DEFAULT_OUTPUT = ROOT / "runs"


def dump(path, obj):
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_text(json.dumps(obj, ensure_ascii=False, indent=2, allow_nan=False) + "\n", encoding="utf-8")
    tmp.replace(path)


def load(path):
    return json.loads(path.read_text(encoding="utf-8"))


def read_result(directory):
    try:
        result = load(directory / "result.json")
        experiment, rows = result["experiment"], result["rows"]
        if (experiment["lesson"] not in LESSONS or not isinstance(experiment["sweep"], dict)
                or not isinstance(experiment["parameters"], dict) or not isinstance(result["workload"], str)
                or not isinstance(rows, list) or not rows):
            raise ValueError()
        for row in rows:
            if (not isinstance(row["settings"], dict) or not isinstance(row["parameters"], dict)
                    or type(row["case"]) is not int or not isinstance(row["metrics"], dict)
                    or type(row["metrics"].get("time_us")) not in (int, float) or row["metrics"]["time_us"] <= 0):
                raise ValueError()
        return result
    except (ValueError, KeyError, TypeError) as exc:
        raise ValueError(tr("فایل نتیجهٔ این اجرا ناقص یا ناخواناست.")) from exc


def local_builds(names):
    """Look for source builds when the handout was extracted away from gem5."""
    queue = deque([(Path.home(), 0), (Path("/opt"), 0)])
    skip = {"build", "node_modules", "dist", "target", "results", "runs", "vendor", "__pycache__",
            "site-packages", "venv", "ext"}
    while queue:
        root, depth = queue.popleft()
        if (root/"SConstruct").is_file() and (root/"src/python/m5").is_dir():
            build = root/"build"
            if build.is_dir():
                try:
                    variants = sorted(build.iterdir(), key=lambda p: (p.name not in ("RISCV", "ALL"), p.name))
                except OSError:
                    variants = ()
                for variant in variants:
                    for n in names:
                        yield variant/n
            continue
        if depth >= 5:
            continue
        try:
            with os.scandir(root) as entries:
                children = [Path(e.path) for e in entries if not e.name.startswith(".") and
                            e.name not in skip and e.is_dir(follow_symlinks=False)]
        except OSError:
            continue
        queue.extend((child, depth + 1) for child in sorted(children, key=lambda p: ("gem5" not in p.name.lower(), p.name)))


def discover(explicit=None):
    names = ("gem5.opt", "gem5.fast", "gem5.debug", "gem5")
    configured = explicit or os.environ.get("GEM5_BIN")
    roots = []
    candidates = []
    if configured:
        path = Path(configured).expanduser()
        found = shutil.which(str(configured)) if not path.exists() else None
        if not path.is_dir():
            candidates = [Path(found) if found else path]
        else:
            roots.append(path)
    else:
        if os.environ.get("GEM5_ROOT"):
            roots.append(Path(os.environ["GEM5_ROOT"]).expanduser())
        launch = Path(os.environ.get("GEM5_LAB_START_DIR") or ROOT).expanduser()
        for loc in (launch, launch.parent, ROOT.parent, Path.cwd(), *list(Path.cwd().parents)[:2]):
            roots += [loc, loc / "gem5"]
        home = Path.home()
        roots += [home/"gem5", home/"src/gem5", home/"workspace/gem5",
                  home/"projects/gem5", Path("/opt/gem5"), Path("/usr/local")]
        candidates.extend(Path(found) for n in names if (found := shutil.which(n)))
    for root in dict.fromkeys(roots):
        dirs = [root, root/"bin", root/"build/RISCV", root/"build/ALL", root/"RISCV", root/"ALL"]
        build = root if root.name == "build" else root/"build"
        if build.is_dir():
            try:
                dirs.extend(sorted(p for p in build.iterdir() if p.is_dir()))
            except OSError:
                pass
        for directory in dirs:
            candidates.extend(directory / n for n in names)
    errors = []
    seen = set()
    fallback = local_builds(names) if not configured else ()
    for path in chain(candidates, fallback):
        if not path.is_file() or not os.access(path, os.X_OK):
            continue
        path = path.resolve()
        if path in seen:
            continue
        seen.add(path)
        try:
            with tempfile.TemporaryDirectory(prefix="gem5-probe-") as tmp:
                proc = subprocess.run([str(path), "--build-info"], cwd=tmp, capture_output=True,
                                      text=True, errors="replace", timeout=15)
            match = re.search(r"^gem5 version\s+(\S+)", proc.stdout, re.M)
            if proc.returncode or not match:
                raise ValueError(tr("اطلاعات ساخت خوانده نشد"))
            if not re.search(r"^\s*USE_RISCV_ISA\s*=\s*(True|1)\s*$", proc.stdout, re.M | re.I):
                raise ValueError(tr("پشتیبانی RISC-V در این ساخت فعال نیست"))
            if int(match[1].split(".")[0]) < 26:
                raise ValueError(tr("مدل‌های این دوره به رابط gem5 نسخهٔ ۲۶ نیاز دارند"))
            from coherence import supports_coherence
            return dict(ready=True, path=str(path), version=match[1], ruby_garnet=supports_coherence(path))
        except (OSError, ValueError, subprocess.TimeoutExpired) as e:
            errors.append(f"{path} — {e}")
    hint = tr("ساخت RISC-V یا ALL را با گزینهٔ --gem5 یا متغیر GEM5_BIN معرفی کنید.")
    return dict(ready=False, error=" | ".join(errors + [hint]))


def new_run(output, doc, simulator):
    normalized, cases = expand(doc, library(output))
    if not simulator.get("ready"):
        raise ValueError(simulator["error"])
    if not (ROOT/"bin"/BINARIES[LESSONS[normalized["lesson"]]["workload"]]).is_file():
        raise ValueError(tr("بسته ناقص است. ZIP را با همهٔ پوشه‌های آن استخراج کنید."))
    if normalized["lesson"]=="coherence" and not simulator.get("ruby_garnet"):
        raise ValueError(tr("برای این کارگاه یک gem5 دارای RISC-V، پروتکل Ruby MI_example، شبکهٔ Garnet و ProtocolTrace متصل کنید."))
    if normalized.get("processors"):
        classes = available(simulator)
        for profile in normalized["processors"].values():
            verify(profile, classes)
    when = datetime.now(timezone.utc)
    run_id = when.strftime("%Y%m%d-%H%M%S-") + uuid.uuid4().hex[:8]
    directory = output / run_id
    directory.mkdir(parents=True)
    state = dict(id=run_id, language=language(), lesson=normalized["lesson"], created=when.isoformat(), status="queued",
                 phase="queued", phase_at=when.isoformat(), events=[dict(phase="queued", at=when.isoformat())],
                 done=0, total=len(cases), message=tr("در صف اجرا"), simulator=simulator)
    dump(directory/"experiment.json", normalized)
    dump(directory/"status.json", state)
    return directory, normalized, cases, state


class Cancelled(Exception):
    pass


def invoke(directory, case_path, simulator, guest_dir, stop, pre_tick=None):
    directory.mkdir(exist_ok=True)
    args = [simulator["path"], "--listener-mode=off", "--outdir="+str(directory),
            str(ROOT/"simulate.py"), str(case_path)]
    if load(case_path)["workload"]=="coherence":
        args[1:1] = ["--debug-flags=ProtocolTrace", "--debug-file=protocol.trace.gz"]
    if pre_tick is not None:
        args.append(str(pre_tick))
    with (directory/"run.log").open("w") as log:
        proc = subprocess.Popen(args, cwd=directory, stdin=subprocess.DEVNULL, stdout=log, stderr=subprocess.STDOUT,
                                env={**os.environ, "GEM5LAB_GUEST_DIR": str(guest_dir)})
        try:
            until = time.monotonic() + 600
            while proc.poll() is None:
                if stop.wait(0.1):
                    raise Cancelled(tr("اجرا به درخواست شما متوقف شد"))
                if time.monotonic() >= until:
                    raise RuntimeError(tr("مهلت ده دقیقه‌ای این حالت پایان یافت"))
        finally:
            if proc.poll() is None:
                proc.kill()
                proc.wait()
    if proc.returncode:
        lines = (directory/"run.log").read_text(errors="replace").splitlines()
        raise RuntimeError(tr("gem5 با کد {0} متوقف شد.\n").format(proc.returncode) + "\n".join(lines[-9:])[-1500:])


def run_experiment(prepared, stop=None):
    with using_language(prepared[3].get("language", "fa")):
        return _run_experiment(prepared, stop)


def _run_experiment(prepared, stop):
    directory, doc, cases, state = prepared
    stop = stop or threading.Event()
    model = LESSONS[doc["lesson"]]
    rows = []
    def update(**values):
        phase = values["phase"]
        at = datetime.now(timezone.utc).isoformat()
        event = dict(phase=phase, at=at)
        case_phases = ("simulate", "measure", "replay", "case_done")
        if phase in case_phases or (phase in ("failed", "cancelled") and state.get("phase") in case_phases):
            event["case"] = values.get("current", state.get("current"))
        if phase == "prepare":
            state["started_at"] = at
        state.setdefault("events", []).append(event)
        state.update(values, phase_at=at)
        dump(directory/"status.json", state)
    with (directory/".lock").open("w") as lock:
        fcntl.flock(lock, fcntl.LOCK_EX)
        try:
            from report import make_reports
            update(status="running", phase="prepare", message=tr("شروع شبیه‌سازی"))
            with tempfile.TemporaryDirectory(prefix="gem5-classroom-", dir="/tmp") as temp:
                # libc's /proc/self/exe read in SE exposes the canonical host
                # path. Stage a regular file at a constant-length ASCII path.
                guest_dir = Path(temp)
                binary = BINARIES[model["workload"]]
                guest = guest_dir/binary
                shutil.copyfile(ROOT/"bin"/binary, guest)
                digest = hashlib.sha256(guest.read_bytes()).hexdigest()
                for n, p in enumerate(cases, 1):
                    if stop.is_set():
                        raise Cancelled(tr("اجرا به درخواست شما متوقف شد"))
                    case = dict(lesson=doc["lesson"], workload=model["workload"], parameters=p, guest_sha256=digest)
                    if "processor_id" in p:
                        case["processor"] = doc["processors"][p["processor_id"]]
                    out = directory / f"case-{n:03}"
                    out.mkdir()
                    dump(out/"case.json", case)
                    settings = {k: (p.get("processor_id", p[k]) if k=="cpu" else p[k]) for k in doc["sweep"]}
                    update(current=n, phase="simulate", case_settings=settings or {"cpu":p.get("processor_id", p["cpu"])}, message=tr("شبیه‌سازی حالت {0} از {1}").format(n, len(cases)))
                    invoke(out, out/"case.json", state["simulator"], guest_dir, stop)
                    update(phase="measure", message=tr("بررسی خروجی و خواندن آمار"))
                    metrics, roi = read_case(out, case)
                    if doc["lesson"] == "energy":
                        update(phase="replay", message=tr("بازاجرای انرژی برای حالت {0} از {1}").format(n, len(cases)))
                        start = int(roi["finalTick"]) - int(roi["simTicks"])
                        replay = out/"energy"
                        invoke(replay, out/"case.json", state["simulator"], guest_dir, stop, start - 1)
                        metrics.update(energy_metrics(replay, case, roi, start))
                    row = dict(case=n, settings=settings, parameters=p, metrics=metrics)
                    if model["workload"]=="coherence":
                        from coherence import read_timeline
                        timeline = read_timeline(out, p, int(roi["simFreq"]))
                        row["coherence"] = timeline
                        metrics["line_invalidations"] = timeline["invalidations"]
                        metrics["watched_access_ns"] = sum(s["access_ns"] for s in timeline["steps"]) / len(timeline["steps"])
                    if model["workload"] in ("processes", "threads", "parallel_roi", "coherence"):
                        row["core_activity"] = measured_core_activity(roi,p["cores"])
                    rows.append(row)
                    update(done=n, phase="case_done")
            if model["workload"] in ("processes", "threads", "parallel_roi"):
                parallel_comparisons(rows)
            if stop.is_set():
                raise Cancelled(tr("اجرا به درخواست شما متوقف شد"))
            update(phase="report", message=tr("ساخت نمودار و گزارش PDF"))
            result = dict(id=state["id"], language=language(), created=state["created"], version=state["simulator"]["version"],
                          experiment=doc, workload=model["workload"], guest_sha256=digest, rows=rows)
            if doc.get("processors"):
                selected = dict.fromkeys(r["parameters"].get("processor_id") for r in rows)
                result["metric_definitions"] = metric_definitions(doc["processors"][k] for k in selected if k)
            make_reports(directory, result)
            if stop.is_set():
                raise Cancelled(tr("اجرا به درخواست شما متوقف شد"))
            dump(directory/"result.json", result)
            update(status="complete", phase="complete", message=tr("گزارش آماده است"))
        except Cancelled as exc:
            update(status="cancelled", phase="cancelled", message=str(exc))
        except Exception as exc:
            update(status="failed", phase="failed", message=str(exc) or type(exc).__name__)
        except KeyboardInterrupt:
            update(status="cancelled", phase="cancelled", message=tr("اجرا از پایانه متوقف شد"))
    return state


def status(directory):
    state = _status(directory)
    if state["status"] != "interrupted":
        state["message"] = saved_message(state["message"], state.get("language", "fa"))
    return state


def _read_state(directory):
    try:
        state = load(directory / "status.json")
        if (not isinstance(state, dict) or state.get("id") != directory.name
                or state.get("lesson") not in LESSONS or state.get("status") not in
                ("queued", "running", "complete", "failed", "cancelled", "interrupted")
                or not all(isinstance(state.get(key), str) for key in ("created", "message"))
                or not all(type(state.get(key)) is int for key in ("done", "total"))):
            raise ValueError()
        return state
    except (TypeError, ValueError) as exc:
        raise ValueError(tr("فایل وضعیت این اجرا ناقص یا ناخواناست.")) from exc


def _status(directory):
    state = _read_state(directory)
    if state["status"] in ("running", "queued"):
        path = directory/".lock"
        if path.exists():
            with path.open() as lock:
                try:
                    fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
                except BlockingIOError:
                    return state
                state = _read_state(directory)
        elif time.time() - (directory/"status.json").stat().st_mtime < 10:
            return state
        if state["status"] in ("running", "queued"):
            state.update(status="interrupted", phase="interrupted", message=tr("برنامه پیش از پایان این اجرا بسته شد"))
    return state


def recorded_counters(output, engine, cls):
    """Use one completed case of this concrete class and its actual measurement interval."""
    if cls not in available(engine):
        raise ValueError(tr("کلاس در gem5 متصل پیدا نشد."))
    standard = {"o3":"RiscvO3CPU","timing":"RiscvTimingSimpleCPU","minor":"RiscvMinorCPU",
                "atomic":"RiscvAtomicSimpleCPU","noncaching":"RiscvNonCachingSimpleCPU"}
    for state in history(output):
        instance = state.get("simulator", {})
        if state["status"]!="complete" or any(instance.get(k)!=engine[k] for k in ("path","version")):
            continue
        directory = output/state["id"]
        try:
            result = read_result(directory)
        except (ValueError, OSError):
            continue
        for row in result["rows"]:
            p = row["parameters"]
            if p.get("processor_class", standard.get(p["cpu"])) != cls:
                continue
            folder = directory/f"case-{row['case']:03}"
            if not (folder/"stats.txt").is_file():
                continue
            blocks = stats_blocks(folder)
            if not blocks:
                continue
            stats = blocks[-1] if result["workload"]=="parallel_roi" else blocks[0]
            prefix = "board.processor.cores.core." if p["cores"]==1 else "board.processor.cores0.core."
            names = sorted(s[len(prefix):] for s in stats if s.startswith(prefix)
                           and len(s)-len(prefix)<=96 and STAT_NAME.fullmatch(s[len(prefix):]))
            return dict(run=state["id"], case=row["case"], stats=names)
    return dict(run=None, case=None, stats=[])


def history(output):
    if not output.is_dir():
        return []
    entries = []
    for path in sorted(output.iterdir(), reverse=True):
        if RUN_ID.fullmatch(path.name) and (path/"status.json").is_file():
            try:
                entry = status(path)
            except (OSError, ValueError):
                # Keep the archive visible and the rest of the history usable.
                try:
                    created = datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).isoformat()
                except OSError:
                    continue
                entry = dict(id=path.name, lesson=None, created=created, status="unreadable")
            entry.pop("events", None)
            entries.append(entry)
    return sorted(entries, key=lambda x: x["created"], reverse=True)

