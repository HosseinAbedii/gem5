"""Build the public demo from a clean checkout of the local classroom source.

Usage: python3 -B .build/build.py /path/to/gem5 /path/to/empty/output
All published experiments are generated here. The builder does not read run
history, access an engine, or start a simulator.
"""
import argparse
import csv
import json
import re
import shutil
import sys
from pathlib import Path


UI_MESSAGES = {
    "دموی آزمایشگاه gem5": "gem5 Lab Demo",
    "دمو با داده‌های فرضی": "Demo with fictional data",
    "تنظیمات و JSON را تغییر دهید و اثرشان را روی نقشه ببینید. نتایج نمونه ثابت‌اند. برای اجرای واقعی و دریافت PDF از ویزارد استفاده کنید.":
        "Edit the settings or JSON and see the architecture update. Example results are fixed. Use the wizard for real runs and PDFs.",
    "ویزارد ویندوز": "Windows wizard",
    "ویزارد اوبونتو": "Ubuntu wizard",
    "نتایج نمونه": "Sample results",
    "تاریخچهٔ نتایج نمونه": "Sample result library",
    "انتخاب نتیجهٔ نمونه": "Choose a sample result",
    " نتیجهٔ نمونه": " sample results",
    "مشاهدهٔ نتایج نمونه": "View sample results",
    "مشاهدهٔ نتیجهٔ این مدل": "View this model's sample result",
    "تنظیمات نمونه": "Example settings",
    "حالت‌های نمونه را روی نقشه انتخاب کنید.": "Select example cases on the architecture map.",
    "این داده‌ها برای آشنایی با رابط ساخته شده‌اند.": "These fictional data illustrate the lab interface.",
    "جدول داده‌های نمونه": "Example data table",
    "جدول داده‌ها": "Data table",
    "عددهای طلایی روی قطعه‌ها از داده‌های فرضی همین حالت‌اند.":
        "Gold numbers on the components come from this case's fictional data.",
    "داده‌های فرضی همین حالت": "Fictional data for this case",
    "نمونه پیدا نشد.": "Example not found.",
    "ویرایشگر دمو بارگذاری نشد. صفحه را دوباره باز کنید.": "The sandbox could not load. Reload this page.",
    "گزارش نمونه PDF": "Example PDF report",
    "کلاس نمونهٔ RISC-V": "Example RISC-V class",
    "در حال خواندن کلاس‌های نمونهٔ RISC-V…": "Loading example RISC-V classes…",
    "کلاس این مدل در فهرست نمونه‌های دمو وجود ندارد.": "This class is not in the demo catalogue.",
    "برای اجرای آزمایش از ویزارد استفاده کنید.": "Use the wizard to run the experiment.",
    "مدل پردازنده در این مرورگر ذخیره می‌شود.": "The processor profile is saved in this browser.",
    "برای دیدن محیط دمو JavaScript را فعال کنید.": "Enable JavaScript to explore the lab demo.",
    "اجرای واقعی از طریق ویزارد روی کامپیوتر شما انجام می‌شود.":
        "Use the wizard to run real simulations on your computer.",
}
RELEASE = "https://github.com/HosseinAbedii/gem5/releases/latest/download/"
CREATED = "2026-01-01T00:00:00+00:00"
SAMPLES = {
    "commit": ([36, 27, 24], {"commit_full": [5200, 1700, 0]}),
    "cpu": ([42, 33, 24, 19, 51], {}),
    "cache": ([46, 28], {"l1d_misses": [4140, 1420], "l1d_rate": [20.7, 7.1], "l2_misses": [1000, 810]}),
    "ram": ([137, 109], {"dram_read_bytes": [262144, 262144], "dram_latency_ns": [56.4, 44.8],
                         "dram_row_hit": [53.8, 63.4]}),
    "l3": ([307, 271, 207], {"dram_bytes": [1671168, 1425408, 647168],
                             "l3_accesses": [None, 24000, 24000], "l3_hits": [None, 4080, 16080],
                             "l3_misses": [None, 19920, 7920], "l3_miss_latency_ns": [None, 83, 80]}),
    "minor_pipeline": ([40, 47, 60], {}),
    "processes": ([96, 59, 39], {"dram_bytes": [262144, 269248, 284544]}),
    "coherence": ([151, 92], {"noc_packets": [3220, 1590], "noc_flits": [11592, 5620],
                              "line_invalidations": [96, 0], "noc_latency": [38, 21]}),
    "energy": ([36, 27, 24], {"energy_uj": [8.52, 7.56, 7.20]}),
}


def save_json(path, data):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False, separators=(",", ":"), allow_nan=False) + "\n", encoding="utf-8")


def replace(text, old, new):
    if text.count(old) != 1:
        raise ValueError(f"Expected one occurrence of {old!r} in the lab source")
    return text.replace(old, new)


def build_frontend(source, output, english):
    web = source / "web"
    for src in web.iterdir():
        if src.suffix in {".js", ".css", ".woff2", ".html"}:
            shutil.copyfile(src, output / src.name)
    shutil.copyfile(source / "assets/Shabnam-LICENSE.txt", output / "Shabnam-LICENSE.txt")
    shutil.copyfile(source / "assets/FONT-LICENSE.txt", output / "Report-font-LICENSE.txt")
    for name in ("demo.js", "demo.css", "sandbox-worker.js"):
        shutil.copyfile(Path(__file__).with_name(name), output / name)
    (output / ".nojekyll").touch()
    (output / "translations.js").write_text(
        "globalThis.englishMessages = " + json.dumps({**english(), **UI_MESSAGES}, ensure_ascii=True) + ";\n",
        encoding="utf-8",
    )
    path = output / "index.html"
    html = re.sub(r'\b(href|src)="/', r'\1="./', path.read_text(encoding="utf-8"))
    html = replace(html, "<title>آزمایشگاه معماری کامپیوتر | gem5</title>",
                   '<title>دموی آزمایشگاه gem5</title>\n'
                   '<meta name="description" content="دموی تعاملی آزمایشگاه معماری کامپیوتر با داده‌های فرضی و پیوند ویزارد نصب محلی.">')
    html = replace(html, '<script defer src="./app.js"></script>',
                   '<link rel="stylesheet" href="./demo.css"><script defer src="./demo.js"></script>'
                   '<script defer src="./app.js"></script>')
    html = html.replace('id="engine" class="engine"', 'id="engine" class="engine" hidden', 1)
    html = replace(html, " نتایج اجراها</button>", " نتایج نمونه</button>")
    html = replace(html, "کلاس در gem5 متصل", "کلاس نمونهٔ RISC-V")
    html = replace(html, 'id="run"', 'id="run" disabled aria-describedby="run-hint"')
    html = replace(html, '<span id="run-label">اجرای آزمایش</span></button>',
                   '<span id="run-label">اجرای آزمایش</span></button>'
                   '<button id="demo-sample" type="button" class="soft">مشاهدهٔ نتایج نمونه</button>')
    for asset in ("demo.css", "style.css", "processors.css", "study.css", "app.js", "architecture.js", "chart-studio.js",
                  "comparison.js", "internals.js", "plots.js", "topology.js", "translations.js"):
        html = html.replace(f'./{asset}"', f'./{asset}?v=ui-0.6.1"')
    html = html.replace('./demo.js"', './demo.js?v=sandbox-1"')
    html = html.replace('./learning-tour.js"', './learning-tour.js?v=site-tour-2"')
    html = html.replace('./learning-tour.css"', './learning-tour.css?v=ui-0.6.1"')
    html = replace(html, "</div></header>", f"""</div></header>
<section id="install" class="demo-strip" aria-label="دمو با داده‌های فرضی">
  <div class="demo-strip-inner">
    <div><strong>دمو با داده‌های فرضی</strong><p>تنظیمات و JSON را تغییر دهید و اثرشان را روی نقشه ببینید. نتایج نمونه ثابت‌اند. برای اجرای واقعی و دریافت PDF از ویزارد استفاده کنید.</p></div>
    <div class="demo-installer-links">
      <a href="{RELEASE}Gem5-Lab-Setup.exe">ویزارد ویندوز</a>
      <a href="{RELEASE}Gem5-Lab-Linux.run">ویزارد اوبونتو</a>
    </div>
  </div>
</section>
<noscript><p class="demo-noscript">برای دیدن محیط دمو JavaScript را فعال کنید.</p></noscript>""")
    path.write_text(html, encoding="utf-8")

    path = output / "app.js"
    app = path.read_text(encoding="utf-8")
    start = app.index("async function request(path, data) {")
    end = app.index("function feedback", start)
    app = app[:start] + """function request(path, data) {
  return classroomDemo.request(path, data);
}
""" + app[end:]
    app = replace(app, 'activeId = runs.find(r=>live(r.status))?.id || null;', 'activeId = null;')
    app = app.replace("تاریخچهٔ اجراها", "تاریخچهٔ نتایج نمونه").replace("انتخاب اجرای ثبت‌شده", "انتخاب نتیجهٔ نمونه")
    app = app.replace(" اجرای ثبت‌شده", " نتیجهٔ نمونه").replace("نتایج اجراها", "نتایج نمونه")
    start = app.index('  const rubyUnavailable =')
    end = app.index('  const count = Object.keys(doc.sweep)', start)
    app = app[:start] + """  $("run-hint").textContent = translateUI("برای اجرای آزمایش از ویزارد استفاده کنید.");
  $("run").disabled = true;
  $("demo-sample").textContent = translateUI(runs.some(r=>r.lesson === doc.lesson) ? "مشاهدهٔ نتیجهٔ این مدل" : "مشاهدهٔ نتایج نمونه");
""" + app[end:]
    start = app.index('  $(\"run\").onclick=async()=>{')
    end = app.index('  $(\"reuse\").onclick=', start)
    app = app[:start] + '''  $("demo-sample").onclick=async()=>{
    await listRuns();
    const sample = runs.find(entry => entry.lesson === doc.lesson);
    await openRun(sample?.id || runs[0]?.id || null,true);
  };
''' + app[end:]
    app = replace(app, 'translateUI(\"نتایج آزمایش · \")+stamp(state.created)', 'translateUI("نتایج نمونه")')
    app = replace(app, 'meta.append(statusTag(state.status),el(\"span\",\"gem5 \"+data.version,\"result-meta\"));',
                  'meta.append(el("strong",translateUI("دمو با داده‌های فرضی"),"demo-result-label"));')
    start = app.index('  downloads.append(link(translateUI(\"دریافت گزارش PDF\")')
    end = app.index('  content.append(meta,downloads', start)
    app = app[:start] + '''  const csv = link(translateUI("جدول CSV"),classroomDemo.resultPath(state.id,"measurements.csv"),"download-link","grid");
  csv.download = state.id + ".csv";
  const config = link(translateUI("مدل JSON"),classroomDemo.resultPath(state.id,"experiment.json"),"download-link","braces");
  config.download = state.id + ".json";
  const pdf = link(translateUI("گزارش نمونه PDF"),classroomDemo.resultPath(state.id,"report.pdf"),"pdf","download");
  pdf.download = state.id + "-" + labLanguage + ".pdf";
  downloads.append(pdf,csv,config);
''' + app[end:]
    app = replace(app, 'raw ? translateUI(\"داده‌ها و فایل‌های هر حالت\") : translateUI(\"سایر شمارنده‌های gem5\")',
                  'translateUI("جدول داده‌های نمونه")')
    app = replace(app, 'measurementTable(data,displayed,true,file,state.lesson)', 'measurementTable(data,displayed,false,file,state.lesson)')
    app = replace(app, 'translateUI(\"جدول و فایل‌های خام\")', 'translateUI("جدول داده‌ها")')
    start = app.index('  const method=el(\"details\",null,\"extras result-method\");')
    end = app.index('  switchTab(dataTab);', start)
    app = app[:start] + app[end:]
    route_key = '  const hash=location.hash;'
    app = replace(app, route_key, """  const legacy = {"#results":"#runs","#cpu":"#model=cpu","#memory":"#model=ram","#cores":"#model=processes"};
  const hash=legacy[location.hash] ?? location.hash;""")
    app = replace(app, '  await listRuns();await followAddress(false);', '  await listRuns();bump(false);await followAddress(false);')
    app = app.replace("gem5-model-drafts", "gem5-demo-drafts").replace("gem5-classroom-draft-v1", "gem5-demo-draft-v1")
    app = replace(app, 'meta.append(el("span",stamp(r.created)),statusTag(r.status))', 'meta.append(el("span",translateUI("نتایج نمونه"),"status-tag complete"))')
    path.write_text(app.rstrip() + "\n", encoding="utf-8")

    path = output / "style.css"
    path.write_text(path.read_text(encoding="utf-8").replace("url('/Shabnam-", "url('./Shabnam-"), encoding="utf-8")

    path = output / "architecture.js"
    arch = path.read_text(encoding="utf-8")
    for original, demo in (
        ("عددهای طلایی روی قطعه‌ها از آمار همین حالت‌اند.", "عددهای طلایی روی قطعه‌ها از داده‌های فرضی همین حالت‌اند."),
        ("اندازه‌گیری همین حالت از آمار gem5.", "داده‌های فرضی همین حالت"),
    ):
        arch = replace(arch, original, demo)
    path.write_text(arch, encoding="utf-8")

    path = output / "processors.js"
    profiles = path.read_text(encoding="utf-8")
    profiles = replace(profiles, "در حال خواندن کلاس‌های پردازنده از gem5 متصل…", "در حال خواندن کلاس‌های نمونهٔ RISC-V…")
    profiles = replace(profiles, "کلاس این مدل در gem5 متصل وجود ندارد.", "کلاس این مدل در فهرست نمونه‌های دمو وجود ندارد.")
    profiles = replace(profiles, "const allowed=info.lessons.cpu.availability;", "const allowed=info.processor_knobs;")
    profiles = replace(profiles, 'recordedPicker(cls);', '$("profile-recorded").hidden=true;')
    path.write_text(profiles, encoding="utf-8")
    path = output / "coherence.js"
    ruby = path.read_text(encoding="utf-8")
    ruby = replace(ruby, 'raw,note,link(translateUI(\"دریافت ردپای اصلی Ruby\"),source,\"download-link\",\"download\")', 'raw,note')
    path.write_text(ruby, encoding="utf-8")


def synthetic_coherence(shared):
    addresses = ["0x10000"] if shared else ["0x10000", "0x10040"]
    states = [["I", "I"] for _ in addresses]
    steps = []
    for index, (op, core, access) in enumerate((
        ("read", 0, 42), ("read", 1, 68 if shared else 42),
        ("write", 0, 72 if shared else 5), ("reread", 1, 71 if shared else 5),
    )):
        line = 0 if shared else core
        new_states = ["M" if k == core else "I" for k in range(2)]
        tick = (index + 1) * 100000
        events = [dict(core=k, line=line, before=before, after=after, tick=tick,
                       event="Transfer" if after == "M" else "Invalidate")
                  for k, (before, after) in enumerate(zip(states[line], new_states)) if before != after]
        states[line] = new_states
        steps.append(dict(round=1, op=op, core=core, line=line, states=[state.copy() for state in states],
                          tick=tick, word=1 if index >= 2 and (shared or core == 0) else 0,
                          access_ns=access, events=events))
    return dict(addresses=addresses, steps=steps)


def result_rows(lesson, experiment, cases):
    times, counters = SAMPLES[lesson]
    if len(cases) != len(times) or any(len(values) != len(cases) for values in counters.values()):
        raise ValueError(f"Update fictional metrics for the new template of {lesson}")
    rows = []
    for index, (parameters, time) in enumerate(zip(cases, times)):
        cores = parameters["cores"]
        instructions = 43200
        per_core_cycles = round(time * parameters["clock_mhz"])
        cycles = per_core_cycles * cores
        metrics = dict(time_us=time, instructions=instructions, cycles=cycles,
                       ipc=instructions / cycles, cpi=cycles / instructions)
        metrics.update({key: values[index] for key, values in counters.items() if values[index] is not None})
        if "dram_read_bytes" in metrics:
            metrics["dram_read_bw"] = metrics["dram_read_bytes"] / time
        if metrics.get("l3_accesses"):
            metrics["l3_hit_rate"] = 100 * metrics["l3_hits"] / metrics["l3_accesses"]
        if metrics.get("energy_uj"):
            metrics["power_w"] = metrics["energy_uj"] / time
        row = dict(case=index+1, settings={key: parameters[key] for key in experiment["sweep"]},
                   parameters=parameters, metrics=metrics)
        if lesson == "coherence":
            row["coherence"] = synthetic_coherence(parameters["line_layout"] == "shared")
        rows.append(row)
    return rows


def write_csv(path, rows):
    fields = list(rows[0]["settings"])
    metrics = list(dict.fromkeys(key for row in rows for key in row["metrics"]))
    with path.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.writer(stream, lineterminator="\n")
        writer.writerow(["fictional", "case", *fields, *metrics])
        for row in rows:
            writer.writerow(["true", row["case"], *[row["settings"][key] for key in fields],
                             *[row["metrics"].get(key, "") for key in metrics]])


def build_data(source, output):
    sys.path.insert(0, str(source))
    from architecture import ARCHITECTURE_VERSION, default_field, measured, scene
    from catalog import CPU_KNOBS, CPU_MODELS, FIELDS, LESSONS, expand, value_label
    from i18n import LANGUAGES, english, using_language
    from measure import METRICS, parallel_comparisons
    from processors import SUGGESTED, SUGGESTIONS
    from cpu_probe import NATIVE
    import report

    class DemoPDF(report.ClassroomPDF):
        def header(self, title, sub, detail=None):
            note = "دمو با داده‌های فرضی"
            badge = UI_MESSAGES[note] if self.result["language"] == "en" else note
            super().header(title, sub, badge + (" · " + detail if detail else ""))

    report.ClassroomPDF = DemoPDF
    classes = {
        "Riscv" + names[0]: dict(family=family, config_type="Base" + names[0], native=NATIVE.get(family, {}))
        for family, names in CPU_MODELS.items()
    }
    modules = {
        "student_lab/" + name + ".py": (source / (name + ".py")).read_text(encoding="utf-8")
        for name in ("architecture", "catalog", "cpu_probe", "i18n", "illustration", "internals", "measure", "processors")
    }
    # Advisory file locking is specific to the local processor library.
    processors_path = "student_lab/processors.py"
    modules[processors_path] = replace(modules[processors_path], "import fcntl\n", "")
    modules["student_lab/sandbox.py"] = Path(__file__).with_name("sandbox.py").read_text(encoding="utf-8")
    modules["student_lab/assets/i18n/en.json"] = (source / "assets/i18n/en.json").read_text(encoding="utf-8")
    modules["scripts/run_phase05_dram_energy.py"] = (source.parent / "scripts/run_phase05_dram_energy.py").read_text(encoding="utf-8")
    save_json(output / "sandbox-modules.json", modules)

    build_frontend(source, output, english)
    for locale in LANGUAGES:
        target = output / "demo-data" / locale
        with using_language(locale):
            save_json(target / "info.json", dict(
                engine=dict(ready=False, ruby_garnet=False), fields=dict(FIELDS), lessons=dict(LESSONS),
                metrics=dict(METRICS), processors=dict(CPU_MODELS), processor_library={}, processor_knobs=CPU_KNOBS,
                architecture_version=ARCHITECTURE_VERSION,
            ))
            save_json(target / "processor-classes.json", dict(classes=classes, suggestions=SUGGESTED, counters=dict(SUGGESTIONS)))
            experiments = {}
            for lesson, model in LESSONS.items():
                experiment, cases = expand(model["template"])
                experiments[lesson] = experiment, cases
                field = default_field(experiment)
                labels = [" · ".join(FIELDS[key]["label"] + " " + str(value_label(key, parameters[key]))
                                     for key in experiment["sweep"]) for parameters in cases]
                scenes = {key: [scene(lesson, parameters, key) for parameters in cases] for key in model["fields"]}
                internals, indexes = [], {}
                for pictures in scenes.values():
                    for picture in pictures:
                        structure = picture["internals"]
                        signature = json.dumps(structure, sort_keys=True, ensure_ascii=False)
                        if signature not in indexes:
                            indexes[signature] = len(internals)
                            internals.append(structure)
                        picture["internals"] = indexes[signature]
                save_json(target / "models" / (lesson + ".json"), dict(
                    experiment=experiment, template=model["template"], cases=labels, field=field, internals=internals, scenes=scenes,
                ))

            history = []
            for lesson in SAMPLES:
                model = LESSONS[lesson]
                experiment, cases = experiments[lesson]
                run_id = "demo_" + lesson
                run = target / "runs" / run_id
                field = default_field(experiment)
                rows = result_rows(lesson, experiment, cases)
                if lesson == "processes":
                    parallel_comparisons(rows)
                state = dict(id=run_id, lesson=lesson, created=CREATED, status="complete", done=len(rows), total=len(rows))
                history.append(state)
                observation = "این داده‌ها برای آشنایی با رابط ساخته شده‌اند."
                result = dict(id=run_id, version="demo", fictional=True, language=locale, architecture_version=ARCHITECTURE_VERSION,
                              workload=model["workload"], rows=rows, experiment=experiment, observation=UI_MESSAGES[observation]
                              if locale == "en" else observation)
                result["guest_sha256"] = "Example data" if locale == "en" else "داده‌های فرضی"
                if lesson == "coherence":
                    for row in rows:
                        steps = row["coherence"]["steps"]
                        row["metrics"]["watched_access_ns"] = sum(step["access_ns"] for step in steps) / len(steps)
                report.write_pdf(run / "report.pdf", result)
                save_json(run / "result.json", dict(state=state, experiment=experiment, result=result, default_field=field))
                save_json(run / "experiment.json", experiment)
                write_csv(run / "measurements.csv", rows)
                save_json(run / "architecture.json", {
                    key: {str(case) if case is not None else "default": measured(result, key, case)
                          for case in (None, *range(1, len(rows) + 1))}
                    for key in (experiment["sweep"] or model["fields"])
                })
            save_json(target / "runs.json", history)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("checkout", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    build_data(args.checkout.resolve() / "student_lab", args.output.resolve())
