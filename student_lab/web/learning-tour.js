"use strict";

let siteTourPreview = false;

function initLearningTour() {
  const name = "gem5-classroom-site-tour-v2:" + location.pathname.replace(/index\.html$/, "");
  const demo = Boolean(document.querySelector(".demo-strip"));
  const english = labLanguage === "en";
  const words = english ? {
    launch: "Site tour", previous: "Back", next: "Next", finish: "Finish", close: "Close tour",
    open: "Open this section", shortcuts: "Keyboard shortcuts",
    keys: [["Space", "Next"], ["Backspace", "Back"], ["Esc", "Close"]],
    progress: (n, total) => "Step " + n + " of " + total,
    noResults: "These tools appear after a run finishes.",
  } : {
    launch: "راهنمای سایت", previous: "قبلی", next: "بعدی", finish: "پایان", close: "بستن تور",
    open: "باز کردن این بخش", shortcuts: "میانبرهای صفحه‌کلید",
    keys: [["Space", "بعدی"], ["Backspace", "قبلی"], ["Esc", "بستن"]],
    progress: (n, total) => "مرحلهٔ " + n + " از " + total,
    noResults: "این ابزارها پس از پایان یک اجرا در همین بخش نمایش داده می‌شوند.",
  };
  const steps = [
    {
      target: ".workspace-nav",
      fa: ["گشت در آزمایشگاه", "«میز آزمایش» محل انتخاب مدل و تغییر تنظیمات است. «نتایج» نمودارها و گزارش‌ها را باز می‌کند. با «راهنمای سایت» هر وقت بخواهید می‌توانید این تور را دوباره ببینید."],
      en: ["Find your way around", "The Workbench is where you choose models and change their settings. Results opens charts and reports. Use Site tour to reopen this guide at any time."],
    },
    {
      target: "#language-switch",
      fa: ["زبان رابط", "دکمهٔ فا / en زبان منوها، پیام‌ها و نمایش نتایج را عوض می‌کند. تور هم به زبان انتخاب‌شده نمایش داده می‌شود."],
      en: ["Interface language", "Use فا / en to switch the menus, messages and result views. The tour follows the language you choose."],
    },
    {
      target: demo ? ".demo-installer-links" : "#engine",
      fa: demo ? ["نصب و اجرای محلی", "ویزارد ویندوز یا اوبونتو آزمایشگاه را روی کامپیوتر خودتان راه می‌اندازد. در سندباکس می‌توانید تنظیمات را عوض کنید و نتایج فرضی را ببینید."] :
        ["وضعیت اتصال به gem5", "این نشان می‌گوید لب شبیه‌ساز را پیدا کرده است یا نه. با باز کردن آن می‌توانید مسیر gem5 را مشخص کنید یا جست‌وجوی خودکار را دوباره انجام دهید."],
      en: demo ? ["Local setup", "The Windows and Ubuntu wizards set up the lab on your computer. The sandbox lets you edit settings and inspect fictional results."] :
        ["gem5 connection", "This indicator shows whether the lab found gem5. Open it to specify the simulator path or retry automatic discovery."],
    },
    {
      lesson: "cpu", library: true, target: "#course summary",
      fa: ["کتابخانهٔ مدل‌ها", "مدل‌ها بر اساس موضوع مرتب شده‌اند. باز کردن یک گروه، کارگاه‌های آن را نشان می‌دهد. انتخاب هر کارگاه، فرم، نقشه و تنظیمات همان مدل را باز می‌کند."],
      en: ["Model library", "Models are grouped by topic. Expand a group to see its workbenches. Selecting a workbench opens its form, architecture map and settings."],
    },
    {
      lesson: "cpu", library: true, target: "#nav-search",
      fa: ["جست‌وجو در فهرست", "در میز آزمایش، نام مدل یا پارامتر را وارد کنید تا فهرست محدود شود. در بخش نتایج، همین کادر فهرست اجراها یا نمونه‌ها را جست‌وجو می‌کند."],
      en: ["Search the sidebar", "In the workbench, search by model or parameter name. In Results, the same search box filters runs or sample entries."],
    },
    {
      lesson: "cpu", target: "#cpu-controls .processor-head",
      fa: ["انتخاب مدل پردازنده", "حالت «یک مدل» برای انتخاب یک CPU است و «مقایسه» چند CPU را وارد آزمایش می‌کند. گزینه‌های فرم بر اساس سازگاری پردازنده تغییر می‌کنند."],
      en: ["Processor selection", "Single model picks one CPU. Compare adds multiple CPU models to the experiment. Available fields depend on the selected processors."],
    },
    {
      lesson: "cpu", target: "#add-processor",
      fa: ["پردازنده‌های سفارشی", "از اینجا می‌توانید یک کلاس پایه را انتخاب کنید و تنظیمات و شمارنده‌های آن را در یک مدل جدا ذخیره کنید. پنجرهٔ ساخت، ورود و خروج JSON پردازنده را هم دارد."],
      en: ["Custom processors", "Choose a base class and save its settings and counters as a separate processor model. The builder also imports and exports processor JSON."],
    },
    {
      lesson: "processes", target: "#cpu-controls .core-choices",
      fa: ["تعداد هسته‌ها", "کنترل هسته‌ها بین یک، دو و چهار هسته جابه‌جا می‌شود یا آن‌ها را در یک مقایسه قرار می‌دهد. اگر مدل فعلی تک‌هسته‌ای باشد، انتخاب چند هسته کارگاه موازی را باز می‌کند."],
      en: ["Core count", "Choose one, two or four cores, or include all three in one comparison. From a single-core-only model, choosing multiple cores opens the multiprocessing workbench."],
    },
    {
      lesson: "ram", target: "#architecture-view .map-heading", circuit: true,
      fa: ["نقشهٔ معماری", "نقشه مسیر درخواست و اجزای درگیر را از روی تنظیمات فعلی ترسیم می‌کند. انتخاب حالت روی نقشه یا تمرکز روی یک پارامتر، قطعهٔ مربوط را برجسته می‌کند."],
      en: ["Architecture map", "The map draws the request path and components from your current settings. Select a case or focus a parameter to highlight the relevant component."],
    },
    {
      lesson: "ram", target: "#work-internals h2", ready: "#work-internals:not([hidden])",
      fa: ["ساختار داخلی قطعه‌ها", "اینجا می‌توانید جزئیات CPU، هسته‌ها، کش‌ها و RAM را ببینید. نما با مدل و حالت انتخابی به‌روز می‌شود و تنظیمات قطعه را کنار شکل آن می‌گذارد."],
      en: ["Inside each component", "Inspect the CPU, cores, caches and RAM here. The view updates with your model and selected case and places the component settings next to its diagram."],
    },
    {
      lesson: "ram", target: "#fields .field-grid label",
      fa: ["فرم تنظیمات", "پارامترها در گروه‌هایی مثل کش و حافظه، پردازنده و بار کاری قرار دارند. مقدار یا گزینهٔ هر فیلد روی پیکربندی این مدل اثر می‌گذارد."],
      en: ["Settings form", "Fields are grouped into areas such as caches and memory, processor, and workload. Each field changes the configuration of this model."],
    },
    {
      lesson: "ram", target: "#add-axis",
      fa: ["محورهای مقایسه", "هر محور چند مقدار برای یک پارامتر تعریف می‌کند. اگر بیش از یک محور فعال باشد، هر ترکیب از مقدارها یک حالت مستقل می‌سازد. تعداد حالت‌ها پایین فرم دیده می‌شود."],
      en: ["Comparison axes", "An axis gives a parameter several values. With multiple axes, every value combination becomes a separate case. The case count appears below the form."],
    },
    {
      lesson: "ram", target: "#json-tab",
      fa: ["ویرایش JSON", "زبانهٔ JSON همان پیکربندی فرم را به صورت متن نشان می‌دهد. بررسی JSON قالب، مقدارها و سازگاری آن‌ها را کنترل می‌کند. می‌توانید دوباره به فرم برگردید."],
      en: ["JSON editor", "The JSON tab shows the same configuration as editable text. Validation checks its format, values and compatibility. You can switch back to the form."],
    },
    {
      lesson: "ram", target: ".file-actions",
      fa: ["ورود و ذخیرهٔ تنظیمات", "«ورود فایل JSON» یک پیکربندی ذخیره‌شده را در میز آزمایش باز می‌کند. «ذخیرهٔ مدل JSON» تنظیمات فعلی را برای انتقال یا استفادهٔ بعدی دانلود می‌کند."],
      en: ["Import and export settings", "Import JSON opens a saved configuration in the workbench. Export downloads your current configuration for reuse or transfer."],
    },
    {
      lesson: "ram", target: "#run",
      fa: demo ? ["اجرای آزمایش", "اجرای gem5 روی کامپیوتر خودتان انجام می‌شود. در سندباکس، دکمهٔ «مشاهدهٔ نتایج نمونه» نتیجهٔ فرضی را باز می‌کند و ویرایش فرم روی داده‌های نمونه اثری ندارد."] :
        ["اجرا و پیشرفت آزمایش", "این دکمه حالت‌های پیکربندی را اجرا می‌کند. صفحهٔ نتیجه پیشرفت، تعداد حالت‌های تکمیل‌شده و پیام‌های اجرا را نشان می‌دهد."],
      en: demo ? ["Running an experiment", "gem5 runs on your own computer. In the sandbox, View sample results opens fictional data. Editing the form leaves those sample numbers intact."] :
        ["Run and track an experiment", "This button runs the configured cases. The results page shows progress, completed cases and run messages as the simulation proceeds."],
    },
    {
      results: true, library: true, target: "#history .history-item",
      fa: ["فهرست نتایج", "از فهرست کناری می‌توانید یک اجرا یا نتیجهٔ نمونه را باز کنید. «استفاده از این تنظیمات» پیکربندی همان نتیجه را به میز آزمایش برمی‌گرداند."],
      en: ["Result history", "Open a run or sample result from the sidebar. Reuse these settings loads that result’s configuration back into the workbench."],
    },
    {
      results: true, target: ".kpi",
      fa: ["خلاصهٔ اندازه‌گیری‌ها", "کارت‌های بالای نتایج شاخص‌های اصلی مدل و کمینه یا بیشینهٔ آن‌ها را نشان می‌دهند. عنوان و واحد هر شاخص کنار مقدار آن آمده است."],
      en: ["Measurement summary", "The cards summarize the model’s main metrics and show ranges where applicable. Each value carries the metric name and its unit."],
    },
    {
      results: true, tab: "chart", target: "#chart-view-tab",
      fa: ["نمودارها و جدول‌ها", "در زبانهٔ نمودار، نوع نمودار، شاخص و محور را انتخاب می‌کنید. زبانهٔ جدول، مقدارهای هر حالت را کنار هم نشان می‌دهد. نمودار را می‌توانید به SVG ذخیره کنید."],
      en: ["Charts and tables", "Choose the chart type, metric and axis on the Chart tab. The table shows each case’s values side by side. Charts can be saved as SVG."],
    },
    {
      results: true, target: "#structure-result-case",
      fa: ["نقشهٔ نتیجه و مقایسه", "حالت و پارامتر انتخابی مشخص می‌کنند روی نقشهٔ نتیجه چه چیزی دیده شود. در بخش «مقایسهٔ اندازه‌گیری‌ها» می‌توانید یک حالت مرجع انتخاب کنید و اختلاف را ببینید."],
      en: ["Result map and comparisons", "Choose a case and a parameter to inspect on the result map. Use measurement comparisons to select a reference case and see what changed."],
    },
    {
      results: true, target: ".downloads .pdf",
      fa: ["گزارش‌ها و فایل‌ها", "این قسمت لینک PDF، CSV و پیکربندی JSON را دارد. در اجرای محلی، فایل‌های خام هر حالت هم از جدول نتایج در دسترس‌اند."],
      en: ["Reports and files", "This area links to the PDF report, CSV table and JSON configuration. Local runs also expose the raw files for each case in the results table."],
    },
    {
      results: "coherence", lesson: "coherence", target: ".coherence-controls", ready: ".coherence-controls",
      fa: ["بازپخش همدوسی Ruby و Garnet", "در نتایج Ruby و Garnet می‌توانید رویدادهای دسترسی را گام‌به‌گام مرور کنید. کارت هر هسته نشان می‌دهد خط انتخابی در کش آن هسته چه وضعیتی دارد."],
      en: ["Ruby and Garnet replay", "Replay memory accesses one step at a time in Ruby and Garnet results. Each core card shows the state of the selected line in that core’s cache."],
    },
  ];

  const trigger = $("learning-tour");
  const modal = $("tour-dialog");
  const panel = $("tour-panel");
  const outline = $("tour-spotlight");
  $("tour-previous").textContent = words.previous;
  $("tour-open").textContent = words.open;
  $("tour-close").setAttribute("aria-label", words.close);
  $("tour-close").title = words.close;
  const shortcuts = $("tour-shortcuts");
  shortcuts.setAttribute("aria-label", words.shortcuts);
  for (const [key,label] of words.keys) {
    const item = el("span");
    const cap = el("kbd",key);
    cap.dir = "ltr";
    item.append(cap, el("span",label));
    shortcuts.append(item);
  }
  $("tour-previous").setAttribute("aria-keyshortcuts", "Backspace");
  $("tour-next").setAttribute("aria-keyshortcuts", "Space");
  $("tour-close").setAttribute("aria-keyshortcuts", "Escape");
  trigger.textContent = words.launch;
  trigger.hidden = false;

  let current = 0;
  let anchor = null;
  let opening = null;
  let previewLesson = null;
  let generation = 0;
  let requestedSection = null;
  let frame = 0;
  const edge = 12;
  const gap = 14;
  const clamp = (v, min, max) => Math.min(Math.max(v, min), Math.max(min, max));

  function place() {
    frame = 0;
    if (!modal.open) return;
    const width = document.documentElement.clientWidth;
    const height = document.documentElement.clientHeight;
    panel.style.maxHeight = "";
    const panelWidth = panel.offsetWidth;
    const panelHeight = panel.offsetHeight;
    const rect = anchor?.getBoundingClientRect();
    const visible = rect && rect.width && rect.height && rect.right > 0 && rect.left < width &&
      rect.bottom > 0 && rect.top < height;
    outline.hidden = !visible;
    let x = (width - panelWidth) / 2;
    let y = (height - panelHeight) / 2;
    if (visible) {
      const left = Math.max(2, rect.left - 5);
      const top = Math.max(2, rect.top - 5);
      const right = Math.min(width - 2, rect.right + 5);
      const bottom = Math.min(height - 2, rect.bottom + 5);
      Object.assign(outline.style, {left:left+"px", top:top+"px", width:(right-left)+"px", height:(bottom-top)+"px"});
      x = (left + right - panelWidth) / 2;
      if (bottom + gap + panelHeight <= height - edge) y = bottom + gap;
      else if (top - gap - panelHeight >= edge) y = top - gap - panelHeight;
      else if (right + gap + panelWidth <= width - edge) { x = right + gap; y = top; }
      else if (left - gap - panelWidth >= edge) { x = left - gap - panelWidth; y = top; }
      else {
        const above = top - gap - edge;
        const below = height - bottom - gap - edge;
        if (Math.max(above, below) >= 92) {
          panel.style.maxHeight = Math.max(above, below) + "px";
          y = below >= above ? bottom + gap : Math.max(edge, top - gap - panel.offsetHeight);
        }
      }
    }
    panel.style.left = clamp(x, edge, width - panelWidth - edge) + "px";
    panel.style.top = clamp(y, edge, height - panel.offsetHeight - edge) + "px";
  }

  function reposition() {
    if (!frame) frame = requestAnimationFrame(place);
  }

  function circuitTarget() {
    const diagram = $("diagram");
    const selector = mobile.matches ? '[data-part="dram"]' : "svg";
    const ready = circuitViews.has(diagram) && diagram.querySelector(selector);
    if (ready) return Promise.resolve(ready);
    return new Promise(resolve => {
      const observer = new MutationObserver(() => {
        const part = diagram.querySelector(selector);
        if (part) finish(part);
      });
      const timeout = setTimeout(() => finish(null), 1200);
      function finish(part) {
        clearTimeout(timeout);
        observer.disconnect();
        resolve(part);
      }
      observer.observe(diagram, {childList:true, subtree:true});
    });
  }

  function waitVisible(selector) {
    const until = performance.now() + 1200;
    return new Promise(resolve => {
      function check() {
        const part = document.querySelector(selector);
        if (part?.getClientRects().length || performance.now() >= until) resolve();
        else requestAnimationFrame(check);
      }
      check();
    });
  }

  function resultFor(step) {
    const completed = runs.filter(run => run.status === "complete");
    if (typeof step.results === "string") return completed.find(run => run.lesson === step.results);
    return completed.find(run => run.lesson === "processes") ?? completed[0];
  }

  async function show(index) {
    const serial = ++generation;
    current = index;
    panel.scrollTop = 0;
    const step = steps[index];
    const [title, detail] = step[labLanguage];
    const result = step.results && resultFor(step);
    const emptyResult = step.results && !result;
    $("tour-count").textContent = words.progress(format(index + 1), format(steps.length));
    $("tour-title").textContent = title;
    $("tour-description").textContent = detail + (emptyResult ? " " + words.noResults : "");
    $("tour-previous").disabled = index === 0;
    $("tour-next").textContent = index === steps.length - 1 ? words.finish : words.next;
    anchor = null;
    outline.hidden = true;
    clearDrawer(false);
    if (step.results && (result || !step.lesson)) {
      if (view !== "runs" || viewing !== (result?.id ?? null)) await openRun(result?.id ?? null, false, false);
    } else if (step.lesson && (view !== "work" || previewLesson !== step.lesson)) {
      previewLesson = step.lesson;
      adopt(info.lessons[step.lesson].template);
      setView("work");
    }
    if (serial !== generation || !modal.open) return;
    if (step.library && mobile.matches) drawer();
    if (step.tab) $(step.tab + "-view-tab")?.click();
    if (step.ready && !emptyResult) await waitVisible(step.ready);
    const circuit = step.circuit ? await circuitTarget() : null;
    if (serial !== generation || !modal.open) return;
    const target = document.querySelector(step.target);
    const fallback = view === "runs" ? (step.library ? $("nav-title") : $("results-title")) :
      emptyResult ? $("lesson-title") : document.querySelector(".setup .panel-heading");
    anchor = circuit ?? (target?.getClientRects().length ? target : fallback) ?? $("work-view");
    anchor.scrollIntoView({block:"start", inline:"nearest", behavior:"instant"});
    // Give the highlighted control enough space above the edge for its border.
    window.scrollBy({top:-28, behavior:"instant"});
    place();
    $("tour-title").focus({preventScroll:true});
  }

  function start() {
    if (modal.open || siteTourPreview) return;
    opening = {lesson:doc.lesson, run:viewing, isResult:view === "runs", tab:dataTab, y:window.scrollY};
    requestedSection = null;
    previewLesson = null;
    remember();
    siteTourPreview = true;
    try { localStorage.setItem(name, "seen"); } catch {}
    modal.showModal();
    show(0);
  }

  trigger.addEventListener("click", start);
  $("tour-close").onclick = () => modal.close();
  function back() {
    if (current > 0) show(current - 1);
  }
  function next() {
    if (current === steps.length - 1) modal.close();
    else show(current + 1);
  }

  $("tour-previous").onclick = back;
  $("tour-next").onclick = next;
  modal.addEventListener("keydown", event => {
    if (event.ctrlKey || event.altKey || event.metaKey || event.isComposing) return;
    const action = {" ":next, Backspace:back, Escape:() => modal.close()}[event.key];
    if (!action) return;
    event.preventDefault();
    event.stopPropagation();
    if (!event.repeat) action();
  });
  $("tour-open").onclick = () => {
    requestedSection = {
      lesson:doc.lesson, run:viewing, isResult:view === "runs", tab:dataTab,
      library:$("library").classList.contains("expanded"),
    };
    modal.close();
  };
  modal.addEventListener("close", async () => {
    generation++;
    const prior = opening;
    const destination = requestedSection ?? prior;
    opening = null;
    clearDrawer(false);
    try {
      if (!destination) return;
      if (destination.isResult) {
        await openRun(destination.run, Boolean(requestedSection), false);
        $(destination.tab + "-view-tab")?.click();
      } else {
        openLesson(destination.lesson, Boolean(requestedSection), false);
      }
      if (!requestedSection) {
        window.scrollTo({top:prior.y, behavior:"instant"});
        trigger.focus({preventScroll:true});
      } else if (destination.library && mobile.matches) {
        drawer();
        $("nav-search").focus({preventScroll:true});
      } else {
        (view === "runs" ? $("results-title") : $("lesson-title")).focus({preventScroll:true});
      }
    } finally {
      requestedSection = null;
      siteTourPreview = false;
    }
  });
  window.addEventListener("resize", reposition);
  window.addEventListener("scroll", reposition, {passive:true});
  document.fonts.ready.then(reposition);
  try {
    if (!localStorage.getItem(name)) start();
  } catch {
    // The tour remains available from its button when storage is disabled.
  }
}
