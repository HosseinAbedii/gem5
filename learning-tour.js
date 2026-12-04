"use strict";

function initLearningTour() {
  const name = "gem5-classroom-learning-tour-v1:" + location.pathname.replace(/index\.html$/, "");
  const demo = Boolean(document.querySelector(".demo-strip"));
  const english = labLanguage === "en";
  const words = english ? {
    launch: "Learning tour", previous: "Back", next: "Next", finish: "Finish", close: "Close tour",
    open: "Open this section", task: "Try it", video: "Watch on YouTube",
    progress: (n, total) => "Step " + n + " of " + total,
  } : {
    launch: "تور یادگیری", previous: "قبلی", next: "بعدی", finish: "پایان", close: "بستن تور",
    open: "باز کردن این بخش", task: "کار شما", video: "دیدن در یوتیوب",
    progress: (n, total) => "مرحلهٔ " + n + " از " + total,
  };
  const stages = [
    {
      lesson: "hello", target: "#run", video: "ExwHz4Z5bXc", start: 880,
      fa: ["اولین آزمایش", "Getting Started · از ۱۴:۴۰ تا ۱۷:۴۵",
        "از اینجا آزمایش مدل انتخابی آغاز می‌شود. در نتیجه، config.ini تنظیمات اعمال‌شده و stats.txt شمارنده‌های gem5 را نشان می‌دهد.",
        "با ویزارد، لب را روی کامپیوتر خود باز کنید. Hello را اجرا کنید و یک تنظیم و زمان شبیه‌سازی را ثبت کنید.",
        "در دمو «نتایج نمونه» را باز کنید و زمان شبیه‌سازی را پیدا کنید. سپس Hello را با ویزارد روی کامپیوتر خود اجرا کنید."],
      en: ["Your first experiment", "Getting Started · 14:40–17:45",
        "This button runs the selected model. In the output, config.ini shows the applied settings and stats.txt contains the gem5 counters.",
        "Open the lab on your computer with the wizard. Run Hello and record one setting and the simulated time.",
        "Open Sample results and find the simulated time. Then run Hello on your computer using the wizard."],
    },
    {
      lesson: "ram", target: "#architecture-view .map-heading", circuit: true, video: "TV6AtNbmLBE",
      fa: ["کش و RAM", "MIT · Caches · ۵:۵۴",
        "این نقشه مسیر درخواست را از پردازنده، از میان کش‌ها تا RAM نشان می‌دهد. خطای کش یعنی داده باید در سطح بعد جست‌وجو شود.",
        "دو حالت DDR را روی نقشه مقایسه کنید. سپس در تمرین، کش را ثابت بگیرید و تفاوت تأخیر خواندن RAM را بررسی کنید."],
      en: ["Cache and RAM", "MIT · Caches · 5:54",
        "This map traces requests from the CPU through the caches to RAM. A cache miss sends the request to the next level.",
        "Compare two DDR cases on the map. In the exercise, hold the cache fixed and compare DRAM read latency."],
    },
    {
      lesson: "cpu", target: "#cpu-controls .processor-head", video: "vfj0-n6JQOE",
      fa: ["مدل پردازنده", "gem5 · CPU Models · بخش‌های TimingSimpleCPU، MinorCPU و O3CPU",
        "انتخاب پردازنده، مدل اجرای دستورها را تغییر می‌دهد. Minor یک خط لولهٔ ترتیبی دارد و O3 می‌تواند دستورهای آماده را خارج از ترتیب اجرا کند.",
        "دو مدل برگه‌تان را در همین بخش انتخاب کنید. بارکاری و فرکانس را ثابت بگیرید و یک تفاوت ساختاری را یادداشت کنید."],
      en: ["Processor models", "gem5 · CPU Models · TimingSimpleCPU, MinorCPU and O3CPU sections",
        "The processor model defines how instructions are executed. Minor uses an in-order pipeline. O3 can execute ready instructions out of order.",
        "Select the two models assigned on your handout. Keep the workload and clock fixed and note one structural difference."],
    },
    {
      lesson: "commit", target: "#axes .axis select", video: "yauQ7o1ZAAw",
      fa: ["خط لوله", "MIT · Basic 5-Stage Pipeline · ۷:۰۱",
        "محور مقایسه برای یک پارامتر چند مقدار می‌سازد. اینجا عرض Commit یعنی سقف تعداد دستورهایی که O3 در هر چرخه نهایی می‌کند.",
        "پردازنده را ثابت بگیرید و فقط ویژگی برگه‌تان را تغییر دهید. نمونهٔ این نما Commit است. برای مسیرهای دیگر، ROB یا تأخیر Decode تا Execute در Minor را باز کنید."],
      en: ["Pipeline", "MIT · Basic 5-Stage Pipeline · 7:01",
        "A comparison axis varies one parameter across cases. Here, commit width limits how many instructions O3 can retire in one cycle.",
        "Keep the CPU fixed and vary the knob on your handout. This screen shows commit width. Use the ROB or Minor pipeline lesson if your handout calls for it."],
    },
    {
      lesson: "processes", target: "#cpu-controls .core-choices", resultTarget: "#chart-view-tab",
      video: "y5gPFB6uiYA",
      fa: ["چند هسته و خواندن نتیجه", "MIT · Thread-Level Parallelism · ۵:۱۷",
        "در چندپردازشی، کار بین هسته‌ها تقسیم می‌شود. نمودار نتیجه نشان می‌دهد با اضافه‌شدن هسته‌ها زمان چقدر تغییر می‌کند.",
        "حجم کل داده را ثابت بگیرید. در نتایج، زمان ۱، ۲ و ۴ هسته را کنار هم بگذارید و شتاب را با زمان تک‌هسته‌ای همان سری حساب کنید.",
        "در نتیجهٔ فرضی، زمان ۱، ۲ و ۴ هسته را ببینید و شتاب هر حالت را حساب کنید. برای اندازه‌گیری خودتان، آزمایش را در نسخهٔ محلی اجرا کنید."],
      en: ["Multiple cores and results", "MIT · Thread-Level Parallelism · 5:17",
        "Multiprocessing divides work across cores. The result chart shows how runtime changes as cores are added.",
        "Keep the total amount of data fixed. Compare the times for 1, 2 and 4 cores, then calculate speedup using the matching single-core run.",
        "Use the fictional 1-, 2- and 4-core times to calculate speedup. Run the experiment in the installed lab for your own measurements."],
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
  $("tour-task-label").textContent = words.task;
  trigger.textContent = words.launch;
  trigger.hidden = false;

  let current = 0;
  let anchor = null;
  let opening = null;
  let generation = 0;
  let keepSection = false;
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

  async function show(index) {
    const serial = ++generation;
    current = index;
    panel.scrollTop = 0;
    const stage = stages[index];
    const [title, video, detail, task, demoTask] = stage[labLanguage];
    $("tour-count").textContent = words.progress(format(index + 1), format(stages.length));
    $("tour-title").textContent = title;
    $("tour-description").textContent = detail;
    $("tour-task").textContent = (demo && demoTask) || task;
    const link = $("tour-video");
    link.textContent = video;
    link.setAttribute("aria-label", words.video + " · " + video);
    const url = new URL("https://www.youtube.com/watch");
    url.searchParams.set("v", stage.video);
    if (stage.start) url.searchParams.set("t", stage.start + "s");
    link.href = url.href;
    $("tour-previous").disabled = index === 0;
    $("tour-next").textContent = index === stages.length - 1 ? words.finish : words.next;
    anchor = null;
    outline.hidden = true;
    const result = stage.resultTarget && runs.find(run => run.lesson === stage.lesson && run.status === "complete");
    if (result) await openRun(result.id, false, false);
    else openLesson(stage.lesson, false, false);
    const circuit = stage.circuit ? await circuitTarget() : null;
    if (serial !== generation || !modal.open) return;
    anchor = circuit ?? document.querySelector(result ? stage.resultTarget : stage.target) ?? $("lesson-title");
    anchor.scrollIntoView({block:"start", inline:"nearest", behavior:"instant"});
    // Give the highlighted control enough space above the edge for its border.
    window.scrollBy({top:-28, behavior:"instant"});
    reposition();
    $("tour-title").focus({preventScroll:true});
  }

  function start() {
    if (modal.open) return;
    opening = {lesson:doc.lesson, run:viewing, isResult:view === "runs", y:window.scrollY};
    keepSection = false;
    try { localStorage.setItem(name, "seen"); } catch {}
    modal.showModal();
    show(0);
  }

  trigger.addEventListener("click", start);
  $("tour-close").onclick = () => modal.close();
  $("tour-previous").onclick = () => show(current - 1);
  $("tour-next").onclick = () => current === stages.length - 1 ? modal.close() : show(current + 1);
  $("tour-open").onclick = () => {
    keepSection = true;
    route(view === "runs" ? (viewing ? "#run=" + viewing : "#runs") : "#model=" + doc.lesson);
    modal.close();
  };
  modal.addEventListener("close", async () => {
    generation++;
    const prior = opening;
    opening = null;
    if (prior && !keepSection) {
      if (prior.isResult) await openRun(prior.run, false, false);
      else openLesson(prior.lesson, false, false);
      window.scrollTo({top:prior.y, behavior:"instant"});
      trigger.focus({preventScroll:true});
    } else {
      (view === "runs" ? $("results-title") : $("lesson-title")).focus({preventScroll:true});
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
