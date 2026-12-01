"use strict";
const $ = id => document.getElementById(id);
const number = new Intl.NumberFormat("fa-IR", {maximumFractionDigits: 6});
const format = value => value == null ? "—" : number.format(value);
const shortNumber = new Intl.NumberFormat("fa-IR",{maximumSignificantDigits:4});
const compactValue = value => value == null || Number.isInteger(value) ? format(value) : shortNumber.format(value);
const digits = value => String(value).replace(/[۰-۹]/g, c => String("۰۱۲۳۴۵۶۷۸۹".indexOf(c)))
  .replace(/[٠-٩]/g, c => String("٠١٢٣٤٥٦٧٨٩".indexOf(c))).replace(/٫/g, ".");
const searchable = value => digits(value).toLowerCase().replace(/ي/g,"ی").replace(/ك/g,"ک").replace(/[\u064B-\u065F\u200C\s_-]/g,"");
const copy = value => JSON.parse(JSON.stringify(value));
const titles = {queued:"در صف", running:"در حال اجرا", complete:"تکمیل شد", failed:"خطا", cancelled:"متوقف شد", interrupted:"ناتمام"};
const live = status => status === "running" || status === "queued";
const groups = {"راه‌اندازی":"terminal","حافظه و کش":"layers","پردازنده و خط لوله":"chip","پردازش موازی":"nodes","توان و مساحت":"power"};
const mobile = matchMedia("(max-width:760px)");
let info, doc, mode = "form", view = "work", runs = [], activeId = null, viewing = null, seen = null;
let pending = false, polling = false, historySerial = 0, resultSerial = 0, editorSerial = 0, validationTimer;
let chartKey = "", dataTab = "chart", libraryQuery = {work:"",runs:""};
const expandedGroups = new Map();
let drafts = {};
try { drafts = JSON.parse(localStorage.getItem("gem5-model-drafts") || "{}") || {}; } catch {}
const el = (tag, text, cls) => {
  const node = document.createElement(tag);
  if (text != null) node.textContent = text;
  if (cls) node.className = cls;
  return node;
};
function icon(name, cls = "") {
  const ns = "http://www.w3.org/2000/svg";
  const svg = document.createElementNS(ns, "svg"), use = document.createElementNS(ns, "use");
  svg.setAttribute("class", "ico " + cls); svg.setAttribute("aria-hidden", "true");
  use.setAttribute("href", "#i-" + name); svg.append(use); return svg;
}
function button(title, fn, cls, glyph) {
  const b = el("button", title, cls); b.type = "button";
  if (glyph) b.prepend(icon(glyph)); b.addEventListener("click", fn); return b;
}
function link(title, href, cls, glyph) {
  const a = el("a", title, cls); a.href = href; if (glyph) a.prepend(icon(glyph)); return a;
}
async function request(path, data) {
  const options = data === undefined ? {} : {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)};
  let response;
  try { response = await fetch(path, options); }
  catch { throw Error("ارتباط با آزمایشگاه قطع شده است. اتصال را بررسی کنید و دوباره تلاش کنید."); }
  const out = await response.json();
  if (!response.ok) throw Error(out.error || "درخواست انجام نشد.");
  return out;
}
function feedback(message, ok = false) {
  const box = $("feedback"); box.textContent = message; box.hidden = !message; box.classList.toggle("good",ok);
}
function selectField(spec, value) {
  const select = el("select");
  for (const [v, text] of Object.entries(spec.options)) {
    const option = el("option", /^\d+$/.test(String(text)) ? format(Number(text)) : text);
    option.value = v; select.append(option);
  }
  select.value = String(value); return select;
}
const current = () => info.lessons[doc.lesson];
const cast = (key, v) => typeof info.fields[key].default === "number" ? Number(digits(v)) : v;
function remember() {
  if (!doc) return;
  drafts[doc.lesson] = {doc:copy(doc), mode, raw:mode === "json" ? $("json-box").value : ""};
  try {
    localStorage.setItem("gem5-classroom-draft-v1", JSON.stringify(doc));
    localStorage.setItem("gem5-model-drafts", JSON.stringify(drafts));
  } catch {}
}
function route(hash) {
  if (location.hash !== hash) window.history.pushState(null,"",hash);
}
function currentNav(id, enabled) {
  if (enabled) $(id).setAttribute("aria-current","page"); else $(id).removeAttribute("aria-current");
}
function setView(next) {
  view = next;
  $("workspace").hidden = view !== "work"; $("results").hidden = view !== "runs";
  currentNav("work-view", view === "work"); currentNav("reports-view", view === "runs");
  $("course").hidden = view !== "work"; $("history").hidden = view !== "runs"; $("refresh").hidden = view !== "runs";
  const models = view === "work";
  $("nav-title").textContent = models ? "کتابخانهٔ مدل‌ها" : "تاریخچهٔ اجراها";
  $("mobile-nav-label").textContent = models ? "انتخاب مدل آموزشی" : "انتخاب اجرای ثبت‌شده";
  $("nav-icon").replaceChildren(icon(models ? "book" : "history"));
  $("nav-search").value = libraryQuery[view];
  $("nav-search").placeholder = models ? "جست‌وجوی مدل یا پارامتر" : "جست‌وجوی اجرا یا وضعیت";
  $("nav-search").setAttribute("aria-label", $("nav-search").placeholder);
  clearDrawer(false); library();
}
function clearDrawer(restoreFocus = true) {
  const side = $("library");
  const wasOpen = side.classList.contains("expanded");
  side.classList.remove("expanded"); side.removeAttribute("role"); side.removeAttribute("aria-modal");
  document.body.classList.remove("drawer-open"); $("nav-backdrop").hidden = true;
  $("toggle-nav").setAttribute("aria-expanded","false"); $("main").inert = false; document.querySelector(".top").inert = false;
  if (wasOpen && mobile.matches && restoreFocus) $("toggle-nav").focus();
}
function drawer() {
  if (!mobile.matches) return;
  const side = $("library"); side.classList.add("expanded"); side.setAttribute("role","dialog");
  side.setAttribute("aria-modal","true"); document.body.classList.add("drawer-open");
  $("nav-backdrop").hidden = false; $("toggle-nav").setAttribute("aria-expanded","true");
  $("main").inert = true; document.querySelector(".top").inert = true; $("close-nav").focus();
}
function library() {
  if (!info || !doc) return;
  const q = searchable(libraryQuery[view]);
  if (view === "runs") {
    const host = $("history"); host.replaceChildren();
    const matches = runs.filter(r => searchable([info.lessons[r.lesson]?.title,r.lesson,titles[r.status],stamp(r.created)].join(" ")).includes(q));
    $("nav-count").textContent = format(matches.length) + " اجرای ثبت‌شده";
    if (!matches.length) host.append(el("p",q ? "اجرایی با این جست‌وجو پیدا نشد." : "هنوز اجرایی ثبت نشده است.","empty"));
    for (const r of matches) {
      const b = button(info.lessons[r.lesson]?.title || r.lesson, () => openRun(r.id,true), "history-item" + (r.id === viewing ? " current":""));
      const meta = el("span",null,"history-meta"); meta.append(el("span",stamp(r.created)),statusTag(r.status));
      b.append(meta); if (r.id === viewing) b.setAttribute("aria-current","page"); host.append(b);
    }
    return;
  }
  const host = $("course"), sections = new Map(), query = $("nav-search").value.trim();
  host.replaceChildren(); let hits = 0;
  for (const [id,m] of Object.entries(info.lessons)) {
    const terms = [m.title,m.group,id,m.question,...m.fields,...m.fields.map(k=>info.fields[k].label)];
    if (q && !terms.some(v=>searchable(v).includes(q))) continue;
    if (!sections.has(m.group)) sections.set(m.group,[]);
    sections.get(m.group).push([id,m]); hits++;
  }
  $("nav-count").textContent = format(hits) + (query ? " مدل پیدا شد" : " مدل آموزشی");
  if (!hits) host.append(el("p","مدلی با این واژه پیدا نشد.","empty"),button("پاک کردن جست‌وجو",()=>{libraryQuery.work="";$("nav-search").value="";library();$("nav-search").focus();},"text-btn"));
  for (const [group, items] of sections) {
    const details = el("details"); details.dataset.group = group;
    details.open = Boolean(q) || (expandedGroups.get(group) ?? (group === current().group));
    const summary = el("summary"); summary.append(icon(groups[group] || "book"),el("span",group),el("span",format(items.length),"group-total"),icon("chevron","fold"));
    summary.addEventListener("click",()=>{ if (!q) expandedGroups.set(group,!details.open); });
    details.append(summary);
    for (const [id,m] of items) {
      const b = button(m.title,()=>openLesson(id,true),"lesson-button");
      if (id === doc.lesson) b.setAttribute("aria-current","page"); details.append(b);
    }
    host.append(details);
  }
}
function statusTag(status) {
  const tag = el("span",titles[status] || status,"status-tag "+status);
  tag.prepend(icon(status === "complete" ? "check" : live(status) ? "clock" : "alert")); return tag;
}
function stamp(iso) {return new Date(iso).toLocaleString("fa-IR",{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});}
function drawModel() {
  const model = current();
  const values = key => doc.sweep[key] || [doc.parameters[key] ?? model.base[key] ?? info.fields[key]?.default];
  function value(key, unit = "") {
    const nums = values(key);
    if (!nums.length || nums.some(v=>v == null || typeof v === "number" && !Number.isFinite(v))) return "—";
    return nums.slice(0,3).join(" / ") + (nums.length > 3 ? " …" : "") + unit;
  }
  const clock = ["CPU",value("clock_mhz"," MHz")];
  const l1 = ["L1D",value("l1d_kib"," KiB")], l2 = ["L2",value("l2_kib"," KiB")], dram = ["DDR3","1600"];
  const cpu = ["O3","core"], commit = ["Commit",value("commit_width")], issue = ["Issue",value("issue_width")];
  const diagrams = {
    hello:[["RISC-V","ELF"],clock,["DDR3","256 MiB"]],
    iq:[["Dispatch",""],["IQ",value("iq")],issue],
    lq:[cpu,["LQ",value("lq")],l1],
    rob:[["Rename",""],["ROB",value("rob")],commit],
    branch:[["Predictor",value("predictor")],["Fetch",""],["Decode",""]],
    issue:[["Fetch",""],["Decode",""],issue,commit],
    commit:[["Fetch",""],["Decode",""],issue,commit],
    minor_pipeline:[["Fetch1",""],["Fetch2",""],["Decode",value("minor_width")],["Execute",value("decode_delay"," cyc")]],
    processes:[["CPU",value("cores"," cores")],["L1","private"],["L2","shared"],dram],
    threads:[["CPU",value("cores"," cores")],["L1","private"],["L2","shared"],dram],
    parallel_roi:[["O3",value("cores"," cores")],["L1","private"],["L2",value("shared_kib"," KiB")],dram],
    mshr:[clock,["L1D","MSHR "+value("mshrs")],l2,dram],
    replacement:[clock,["L1D",value("replacement")],l2,dram],
    banks:[clock,l1,["L2",value("banks"," banks")],dram],
    cache_timing:[clock,["L1D",value("access")],l2,dram],
    prefetch:[["Prefetch",value("prefetch")],["L1I / D",""],l2,dram],
    cacti:[clock,["L1D",value("modeled_kib"," KiB")],["CACTI","32 nm"]],
    energy:[commit,["L2","shared"],["DDR3","DRAMPower"]]
  };
  const names = {timing:"Timing",minor:"Minor",o3:"O3"};
  const compare = doc.lesson === "cpu";
  const nodes = compare ? values("cpu").map(v=>[names[v] || v,"CPU"]) : diagrams[doc.lesson] || [clock,l1,l2,dram];
  const target = {hello:"CPU",iq:"IQ",lq:"LQ",rob:"ROB",branch:"Predictor",issue:"Issue",commit:"Commit",minor_pipeline:"Execute",
    processes:"CPU",threads:"CPU",parallel_roi:"L2",mshr:"L1D",replacement:"L1D",banks:"L2",cache_timing:"L1D",prefetch:"Prefetch",
    cacti:"L1D",energy:"Commit",cache:"L1D",memory_total:"L1D",area:"L1D"}[doc.lesson];
  const diagram=$("diagram"); diagram.replaceChildren();diagram.classList.toggle("alternatives",compare);
  const caption=document.querySelector(".scheme figcaption span");caption.textContent=compare?"مدل‌های مورد مقایسه":"نمای مدل";
  nodes.forEach(([name,detail],i)=>{
    if(i && !compare) diagram.append(el("span","","wire"));
    const stage=el("span",name,"stage"+(name===target?" active":""));
    if(detail){stage.title=detail;stage.append(el("small",detail));}
    diagram.append(stage);
  });
}


function valueError(k, value) {
  const f = info.fields[k];
  if (f.options) return Object.hasOwn(f.options,String(value)) ? "" : "یکی از گزینه‌ها را انتخاب کنید.";
  if (!Number.isFinite(value)) return "یک مقدار عددی وارد کنید.";
  if (k !== "cell_um2" && !Number.isInteger(value)) return "یک عدد صحیح وارد کنید.";
  if (value < f.min || value > f.max) return "مقدار باید بین " + format(f.min) + " و " + format(f.max) + " باشد.";
  return "";
}
function axisError(k, values) {
  if (!values.length) return "دست‌کم یک مقدار برای مقایسه وارد کنید.";
  const invalid = values.map(v=>valueError(k,v)).find(Boolean);
  if (invalid) return invalid;
  return new Set(values).size !== values.length ? "مقدار تکراری را حذف کنید." : "";
}
function mark(control, errorBox, message) {
  control.setAttribute("aria-invalid",String(Boolean(message)));
  errorBox.hidden = !message; errorBox.textContent = message;
}
function formSummary() {
  let total = 1, error = "";
  for (const [k,v] of Object.entries(doc.parameters)) error ||= valueError(k,v);
  for (const [k,values] of Object.entries(doc.sweep)) { total *= values.length; error ||= axisError(k,values); }
  if (total > 72) error = "حداکثر ۷۲ حالت در هر آزمایش مجاز است.";
  return {total,error};
}
let jsonState = {count:null,error:""};
function bump(save = true) {
  if (!doc) return;
  const summary = mode === "form" ? formSummary() : {total:jsonState.count,error:jsonState.error};
  const known = summary.total != null && !summary.error;
  $("count").textContent = known ? format(summary.total)+" حالت برای اجرا" : summary.error ? "تنظیمات نیاز به اصلاح دارد" : "در حال بررسی JSON…";
  $("run-hint").textContent = !info.engine.ready ? "اتصال شبیه‌ساز را از بالای صفحه تنظیم کنید." : activeId ? "یک آزمایش در حال اجراست." :
    summary.error || (doc.lesson === "energy" ? "دو اجرای gem5 برای هر حالت انرژی" : "اجرا روی همین رایانه");
  $("run").disabled = pending || Boolean(activeId) || !info.engine.ready || !known;
  $("run-label").textContent = pending ? "در حال ارسال…" : activeId ? "اجرا در جریان است" : "اجرای آزمایش";
  const count = Object.keys(doc.sweep).length;
  $("add-axis").disabled = count >= 3 || count >= current().fields.length;
  drawModel(); if (save) remember();
}
function renderFields(reset = false) {
  const host = $("fields"), open = new Set(Array.from(host.querySelectorAll("details[open]"), e=>e.dataset.group));
  const rendered = host.children.length > 0;
  const order = ["خط لولهٔ Minor","خط لولهٔ O3","مدل مساحت","کش و حافظه","پردازنده","بار کاری"];
  const buckets = new Map();
  for (const k of current().fields) {
    const group = info.fields[k].group;
    if (!buckets.has(group)) buckets.set(group,[]); buckets.get(group).push(k);
  }
  host.replaceChildren();
  const keys = [...buckets.keys()].sort((a,b)=>order.indexOf(a)-order.indexOf(b));
  keys.forEach((g,index)=>{
    const det = el("details"); det.dataset.group = g; det.open = reset || !rendered ? index === 0 : open.has(g);
    const summary = el("summary"); summary.append(icon(g.includes("کش")?"layers":g.includes("خط") || g === "پردازنده"?"chip":"sliders"),el("span",g),icon("chevron","fold"));
    const grid = el("div",null,"field-grid"); det.append(summary,grid);
    for (const k of buckets.get(g)) {
      const f = info.fields[k], label = el("label"), title = el("span",f.label,"field-title");
      if (f.unit) { const u = el("bdi",f.unit,"unit"); u.dir = "ltr"; title.append(u); }
      let input;
      if (f.options) input = selectField(f,doc.parameters[k]);
      else {
        input = el("input"); input.type = "text"; input.inputMode = k === "cell_um2" ? "decimal":"numeric";
        input.dir = "ltr"; input.value = doc.parameters[k] ?? "";
      }
      input.id = "field-"+k; label.htmlFor = input.id; input.disabled = Object.hasOwn(doc.sweep,k);
      if (input.disabled) title.append(el("small","در مقایسه","swept"));
      const error = el("span",null,"input-error"); error.id = "error-"+k; input.setAttribute("aria-describedby",error.id);
      mark(input,error,valueError(k,doc.parameters[k]));
      input.addEventListener(f.options ? "change":"input",()=>{
        const val = input.value.trim(); doc.parameters[k] = val === "" ? null : cast(k,val);
        mark(input,error,valueError(k,doc.parameters[k])); feedback(""); bump();
      });
      label.append(title,input,error); grid.append(label);
    }
    host.append(det);
  });
}
function renderAxes() {
  const host = $("axes"); host.replaceChildren();
  for (const [k,values] of Object.entries(doc.sweep)) {
    const row = el("div",null,"axis"), f = info.fields[k];
    const keys = current().fields.filter(n=>n === k || !Object.hasOwn(doc.sweep,n));
    const select = selectField({options:Object.fromEntries(keys.map(n=>[n,info.fields[n].label]))},k);
    const parameter = el("label",null,"axis-parameter"); parameter.append(el("span","پارامتر مقایسه","input-caption"),select);
    select.id = "axis-key-"+k;
    select.onchange = () => {
      doc.sweep = Object.fromEntries(Object.entries(doc.sweep).map(([name,v])=>name === k ? [select.value,[doc.parameters[select.value]]] : [name,v]));
      renderAxes(); renderFields(); bump(); $("axis-key-"+select.value).focus();
    };
    const entry = el("div",null,"axis-entry"), error = el("span",null,"input-error");
    error.id = "axis-error-"+k;
    let control;
    if (f.options) {
      control = el("div",null,"axis-values"); control.setAttribute("role","group");
      const caption = el("span","مقدارهای مقایسه","input-caption"); caption.id = "axis-label-"+k;
      control.setAttribute("aria-labelledby",caption.id); entry.append(caption,control);
      for (const [v,text] of Object.entries(f.options)) {
        const val = cast(k,v), label = el("label",null,"choice"), check = el("input");
        check.type = "checkbox"; check.checked = values.includes(val);
        check.onchange = () => {
          doc.sweep[k] = check.checked ? [...doc.sweep[k],val] : doc.sweep[k].filter(x=>x !== val);
          mark(control,error,axisError(k,doc.sweep[k])); feedback(""); bump();
        };
        label.append(check,document.createTextNode(/^\d+$/.test(String(text)) ? format(Number(text)) : text)); control.append(label);
      }
    } else {
      control = el("input"); control.type = "text"; control.dir = "ltr"; control.id = "axis-values-"+k;
      control.value = values.map(v=>v ?? "").join(", "); control.placeholder = "4, 8, 16";
      const caption = el("label","مقدارها با فاصله یا ویرگول","input-caption"); caption.htmlFor = control.id;
      control.oninput = () => {
        const raw = digits(control.value).trim();
        doc.sweep[k] = raw ? raw.split(/[,،;؛\s]+/).filter(Boolean).map(Number) : [];
        mark(control,error,axisError(k,doc.sweep[k])); feedback(""); bump();
      };
      entry.append(caption,control);
    }
    control.setAttribute("aria-describedby",error.id); mark(control,error,axisError(k,values));
    const remove = button("",()=>{delete doc.sweep[k]; renderAxes(); renderFields(); bump(); $("add-axis").focus();},"remove-axis","erase");
    remove.title = "حذف محور "+f.label; remove.setAttribute("aria-label",remove.title);
    row.append(parameter,entry,remove,error); host.append(row);
  }
  if (!Object.keys(doc.sweep).length) host.append(el("p","آزمایش با یک مجموعهٔ ثابت از پارامترها اجرا می‌شود.","hint"));
}
function pane(which) {
  mode = which;
  $("form-pane").hidden = which !== "form"; $("json-pane").hidden = which !== "json";
  for (const key of ["form","json"]) {
    const b = $(key+"-tab"); b.setAttribute("aria-selected",String(key === which)); b.tabIndex = key === which ? 0 : -1;
  }
}
function adopt(normalized, raw = null) {
  editorSerial++; clearTimeout(validationTimer);
  doc = copy(normalized); $("crumb").textContent = current().group;
  $("lesson-title").textContent = current().title; $("question").textContent = current().question;
  renderAxes(); renderFields(true); pane(raw == null ? "form" : "json"); feedback("");
  if (raw != null) { $("json-box").value = raw; queueValidation(); }
  else { $("json-message").textContent = ""; bump(); }
  if (view === "work") library();
}
function openLesson(id, writeRoute = false, focus = true) {
  if (!Object.hasOwn(info.lessons,id)) return;
  remember();
  if (doc?.lesson !== id) expandedGroups.set(info.lessons[id].group,true);
  const cached = drafts[id];
  const saved = cached?.doc?.lesson === id && cached.doc.parameters && cached.doc.sweep;
  adopt(saved ? cached.doc : info.lessons[id].template, saved && cached.mode === "json" ? cached.raw : null);
  setView("work"); if (writeRoute) route("#model="+id);
  if (focus) { $("lesson-title").focus({preventScroll:true}); window.scrollTo(0,0); }
}
function parseEditor() {
  try {return JSON.parse($("json-box").value);}
  catch {throw Error("JSON خوانده نشد. ویرگول‌ها، کوتیشن‌ها و نوشتن عددها با رقم لاتین را بررسی کنید.");}
}
async function validated() { return request("/api/validate",mode === "json" ? parseEditor() : doc); }
async function checkJson(serial, announce = false) {
  const raw = $("json-box").value;
  try {
    const result = await validated();
    if (serial !== editorSerial || mode !== "json" || raw !== $("json-box").value) return null;
    jsonState = {count:result.count,error:""}; $("json-box").setAttribute("aria-invalid","false");
    $("json-message").textContent = "JSON معتبر است. "+format(result.count)+" حالت.";
    if (announce) feedback("مدل بررسی شد.",true);
    bump(); return result;
  } catch (e) {
    if (serial !== editorSerial || mode !== "json") return null;
    jsonState = {count:null,error:e.message}; $("json-box").setAttribute("aria-invalid","true");
    $("json-message").textContent = e.message; bump(); return null;
  }
}
function queueValidation() {
  clearTimeout(validationTimer); const serial = ++editorSerial;
  jsonState = {count:null,error:""}; $("json-message").textContent = "در حال بررسی…"; feedback(""); bump();
  validationTimer = setTimeout(()=>checkJson(serial),300);
}
function downloadJson(value) {
  const objectURL = URL.createObjectURL(new Blob([JSON.stringify(value,null,2)+"\n"],{type:"application/json"}));
  const a = link("",objectURL); a.download = value.lesson+".json"; a.click(); setTimeout(()=>URL.revokeObjectURL(objectURL),1000);
}


async function listRuns() {
  const serial = ++historySerial, entries = await request("/api/runs");
  if (serial !== historySerial) return runs;
  const changed = JSON.stringify(entries.map(r=>[r.id,r.status])) !== JSON.stringify(runs.map(r=>[r.id,r.status]));
  runs = entries; activeId = runs.find(r=>live(r.status))?.id || null;
  if (view === "runs" && changed) library();
  bump(false); return runs;
}
function emptyResults() {
  $("result-lesson").textContent = "نتایج اجراها"; $("results-title").textContent = "نتایج آزمایش";
  $("reuse").hidden = true; $("result-message").textContent = "";
  const box = el("div",null,"no-runs"); box.append(icon("chart"),el("h2","هنوز اجرایی ثبت نشده است"),
    el("p","پس از اجرای یک مدل، نمودارها و گزارش PDF آن اینجا در دسترس خواهند بود."),
    button("رفتن به میز آزمایش",()=>openLesson(doc.lesson,true),"soft","sliders")); $("result-body").replaceChildren(box);
}
function measurementTable(data, keys, raw, file, lesson) {
  const wrap = el("div",null,"tablewrap"); wrap.tabIndex = 0; wrap.setAttribute("role","region");
  const caption = raw ? "داده‌ها و فایل‌های هر حالت" : "سایر شمارنده‌های gem5"; wrap.setAttribute("aria-label",caption);
  const table = el("table"); table.setAttribute("aria-label",caption);
  const head = el("thead"), cols = el("tr"), body = el("tbody");
  for (const text of ["حالت",...keys.map(k=>info.metrics[k].join(" ").trim()),...(raw ? ["فایل‌های خام"] : [])]) {
    const th = el("th",text); th.scope = "col"; cols.append(th);
  }
  head.append(cols);
  for (const row of data.rows) {
    const tr = el("tr"), name = el("th"); name.scope = "row";
    const config = Object.entries(row.settings).map(([k,v])=>info.fields[k].label+" "+(info.fields[k].options?.[v] ?? v)).join(" / ");
    name.textContent = format(row.case)+(config ? " · "+config : ""); tr.append(name);
    for (const k of keys) tr.append(el("td",format(row.metrics[k])));
    if (raw) {
      const td = el("td"), path = "case-"+String(row.case).padStart(3,"0")+"/";
      td.append(link("آمار",file(path+"stats.txt")),link("پیکربندی",file(path+"config.ini")),link("لاگ",file(path+"run.log")));
      if (lesson === "energy") td.append(link("آمار انرژی",file(path+"energy/stats.txt"))); tr.append(td);
    }
    body.append(tr);
  }
  table.append(head,body); wrap.append(table); return wrap;
}
function renderChart(holder, data, key) {
  const [label,unit] = info.metrics[key];
  const values = data.rows.map(row=>row.metrics[key]).filter(Number.isFinite);
  const title = el("h3",label); title.id="visual-metric-title";
  const head = el("div",null,"bar-heading"); head.append(title);
  if(unit){const u=el("bdi",unit,"unit");u.dir="ltr";head.append(u);}
  holder.replaceChildren(head); holder.setAttribute("aria-labelledby",title.id);
  if (!values.length) {holder.append(el("p","برای این شاخص مقداری ثبت نشده است.","empty"));return;}
  const low=Math.min(0,...values), high=Math.max(0,...values);
  const scale=v=>high===low?0:1000*(v-low)/(high-low);
  const list=el("ol",null,"bar-list"), ns="http://www.w3.org/2000/svg";
  for (const row of data.rows) {
    const item=el("li"), caption=el("div",null,"bar-caption");
    const settings=Object.entries(row.settings).map(([field,v])=>{
      const option=info.fields[field].options?.[v];
      const text=typeof v==="number"?format(v):option ?? String(v);
      return info.fields[field].label+" "+text;
    });
    const val=row.metrics[key], value=el("bdi",Number.isFinite(val)?compactValue(val):"—","bar-value");
    value.title=Number.isFinite(val)?format(val):"مقدار ثبت نشده";
    const seq=el("span",format(row.case),"case-number");seq.setAttribute("aria-label","حالت "+format(row.case));
    caption.append(seq,el("span",settings.join("، ") || "تنظیمات این اجرا"),value);item.append(caption);
    const track=document.createElementNS(ns,"svg");track.setAttribute("viewBox","0 0 1000 8");
    track.setAttribute("preserveAspectRatio","none");track.setAttribute("class","bar-track");track.setAttribute("aria-hidden","true");
    if(Number.isFinite(val)){
      const rect=document.createElementNS(ns,"rect");
      rect.setAttribute("x",String(Math.min(scale(0),scale(val))));rect.setAttribute("y","0");
      rect.setAttribute("width",String(Math.abs(scale(val)-scale(0))));rect.setAttribute("height","8");track.append(rect);
    }
    item.append(track);list.append(item);
  }
  holder.append(list);
}
function paintResults(state, data) {
  const main = $("result-body"), content = el("div",null,"result-content"); main.replaceChildren(content);
  $("result-message").textContent = "";
  const model = info.lessons[state.lesson]; $("results-title").textContent = model.title;
  $("result-lesson").textContent = "نتایج آزمایش · "+stamp(state.created); $("reuse").hidden = false;
  const base = "/api/runs/"+state.id, file = name=>base+"/files/"+name;
  if (state.status !== "complete") {
    const line = el("div",null,"run-state"); line.append(statusTag(state.status)); content.append(line);
    if (live(state.status)) {
      if (state.id === activeId) {
        const cancel = button("توقف اجرا",async()=>{
          cancel.disabled = true;
          try { await request(base+"/cancel",{}); $("result-message").textContent = "درخواست توقف ارسال شد."; }
          catch (e) { $("result-message").textContent = e.message; cancel.disabled = false; }
        },"soft"); line.append(cancel);
      }
      const progress = el("progress",null,"run-progress"); progress.max=state.total; progress.value=state.done;
      progress.setAttribute("aria-label","پیشرفت شبیه‌سازی");
      const message = el("p",format(state.done)+" از "+format(state.total)+" حالت · "+state.message,"result-meta"); message.setAttribute("role","status");
      content.append(progress,message);
    } else {
      content.append(el("pre",state.message,"failure"),link("دریافت فایل‌های این اجرا",base+"/bundle.zip","download-link","archive"));
    }
    return;
  }
  const scope = data.workload === "parallel_roi" ? "حلقهٔ مشترک هسته‌ها" : data.workload === "roi" ? "حلقهٔ اصلی":"کل برنامه";
  const meta = el("div",null,"subtle-split"); meta.append(statusTag(state.status),el("span","gem5 "+data.version,"result-meta"));
  const downloads = el("div",null,"downloads");
  downloads.append(link("دریافت گزارش PDF",file("report.pdf")+"?download","pdf","download"),
    link("جدول CSV",file("measurements.csv")+"?download","download-link","grid"),
    link("مدل JSON",file("experiment.json")+"?download","download-link","braces"),
    link("همهٔ فایل‌ها (ZIP)",base+"/bundle.zip","download-link","archive"));
  content.append(meta,downloads,el("p",format(data.rows.length)+" حالت · بازهٔ اندازه‌گیری "+scope,"result-meta"));
  if (data.observation) content.append(el("p",data.observation,"notice"));
  const kpis = el("div",null,"kpis");
  for (const key of model.metrics.slice(0,3)) {
    const vals = data.rows.map(row=>row.metrics[key]).filter(Number.isFinite), stat = el("div",null,"kpi");
    const [label,unit] = info.metrics[key]; stat.append(el("span",label+(unit ? " ("+unit+")":"")));
    const lo = vals.length ? Math.min(...vals) : null, hi = vals.length ? Math.max(...vals) : null;
    const amount=el("strong",lo === hi ? compactValue(lo) : compactValue(lo)+" تا "+compactValue(hi));
    amount.title=lo === hi ? format(lo) : format(lo)+" تا "+format(hi);
    stat.append(amount);
    if (data.rows.length > 1) stat.append(el("small",lo === hi ? "در حالت‌های اندازه‌گیری‌شده" : "کمینه تا بیشینه"));
    kpis.append(stat);
  }
  content.append(kpis);
  const tabs = el("div",null,"result-tabs"); tabs.setAttribute("role","tablist"); tabs.setAttribute("aria-label","نمایش نتایج");
  const chartTab = button("نمودار",()=>switchTab("chart")), tableTab = button("جدول و فایل‌های خام",()=>switchTab("table"));
  const chartPane = el("div"), tablePane = el("div");
  function switchTab(next) {
    dataTab = next;
    for (const [k,b,pane] of [["chart",chartTab,chartPane],["table",tableTab,tablePane]]) {
      const on = next === k; b.id = k+"-view-tab"; b.setAttribute("role","tab"); b.setAttribute("aria-selected",String(on));
      pane.id = k+"-view-panel"; pane.setAttribute("role","tabpanel"); pane.setAttribute("aria-labelledby",b.id);
      b.setAttribute("aria-controls",pane.id); b.tabIndex = on ? 0 : -1; pane.hidden = !on;
    }
  }
  tabs.append(chartTab,tableTab); tabKeys(tabs); content.append(tabs,chartPane,tablePane);
  const choices = Object.fromEntries(model.metrics.map(k=>[k,info.metrics[k].join(" ").trim()]));
  if (!Object.hasOwn(choices,chartKey)) chartKey = model.metrics[0];
  const header = el("div",null,"chart-top"), label = el("label","شاخص نمودار"), select = selectField({options:choices},chartKey);
  select.id = "chart-metric"; label.htmlFor = select.id;
  const save = link("ذخیرهٔ نمودار SVG","#","text-btn","download"); header.append(label,select,save);
  const holder = el("section",null,"chart-box"); chartPane.append(header,holder);
  function chart() {
    chartKey = select.value; renderChart(holder,data,chartKey);
    save.href = file("chart-"+chartKey+".svg")+"?download";
  }
  select.onchange=chart; chart();
  tablePane.append(measurementTable(data,model.metrics,true,file,state.lesson));
  const other = [...new Set(data.rows.flatMap(row=>Object.keys(row.metrics)))].filter(k=>!model.metrics.includes(k) && info.metrics[k]);
  if (other.length) {
    const details = el("details",null,"extras"), s = el("summary","شمارنده‌های بیشتر"); s.append(icon("chevron","fold"));
    details.append(s,measurementTable(data,other,false,file,state.lesson)); tablePane.append(details);
  }
  switchTab(dataTab);
}
async function loadRun(id) {
  const serial = ++resultSerial;
  try {
    const value = await request("/api/runs/"+id);
    if (serial !== resultSerial || id !== viewing) return;
    if (view === "runs") {
      const previous = seen?.state;
      if (!previous || previous.id !== id || previous.status !== value.state.status ||
          previous.done !== value.state.done || previous.message !== value.state.message) paintResults(value.state,value.result);
    }
    seen = value;
  } catch(e) { if (serial === resultSerial && view === "runs") $("result-message").textContent = e.message; }
}
async function openRun(id, writeRoute = false, focus = true) {
  const wasSame = view === "runs" && viewing === id && seen;
  if (!wasSame) { seen = null; chartKey = ""; dataTab = "chart"; }
  viewing = id; setView("runs");
  if (writeRoute) route(id ? "#run="+id : "#runs");
  if (!id) { emptyResults(); return; }
  if (!wasSame) {
    $("results-title").textContent="در حال خواندن نتیجه…"; $("reuse").hidden=true;
    $("result-lesson").textContent="نتایج اجراها"; $("result-body").replaceChildren(); $("result-message").textContent="";
  }
  if (focus) { $("results-title").focus({preventScroll:true}); window.scrollTo(0,0); }
  await loadRun(id);
}
async function tick() {
  if (polling || (!activeId && !live(seen?.state?.status))) return;
  polling = true;
  try {
    await listRuns();
    if (view === "runs" && viewing && (!seen || live(seen.state.status))) await loadRun(viewing);
    if (view === "work" && !activeId) seen = null;
  } catch(e) { if(view === "runs") $("result-message").textContent=e.message; }
  finally { polling = false; }
}


function tabKeys(list) {
  list.addEventListener("keydown",event=>{
    const tabs=[...list.querySelectorAll('[role="tab"]')], i=tabs.indexOf(event.target); if(i<0)return;
    const dest={Home:0,End:tabs.length-1,ArrowLeft:(i+1)%tabs.length,ArrowRight:(i+tabs.length-1)%tabs.length};
    if(!Object.hasOwn(dest,event.key))return;
    event.preventDefault(); const next=tabs[dest[event.key]]; next.focus();next.click();
  });
}
function paintEngine(engine) {
  info.engine=engine; $("engine-label").textContent=engine.ready?"شبیه‌ساز متصل":"اتصال شبیه‌ساز";
  $("engine").classList.toggle("ready",engine.ready);
  $("engine-state").textContent=engine.ready?"gem5 "+engine.version+" · RISC-V":"مسیر نصب gem5 را مشخص کنید.";
  $("engine-path").textContent=engine.ready?engine.path:"";
}
async function findEngine(path) {
  const box=$("engine-message"), controls=$("engine-form").querySelectorAll("button");
  box.classList.remove("good");box.textContent="در حال بررسی نصب…";controls.forEach(b=>b.disabled=true);
  try {
    paintEngine(await request("/api/engine",{path}));
    box.classList.add("good");box.textContent="اتصال برقرار شد و مسیر برای دفعات بعد ذخیره شد.";bump(false);
  }catch(e){box.textContent=e.message;}finally{controls.forEach(b=>b.disabled=false);}
}
async function followAddress(focus=true) {
  const hash=location.hash;
  if(hash==="#runs")return openRun(activeId || runs[0]?.id || null,false,focus);
  if(hash.startsWith("#run="))return openRun(hash.slice(5),false,focus);
  if(hash.startsWith("#model=") && Object.hasOwn(info.lessons,hash.slice(7)))return openLesson(hash.slice(7),false,focus);
  if(!hash)return openLesson(doc.lesson,false,focus);
}
async function init() {
  info=await request("/api/info");paintEngine(info.engine);
  let initial=info.lessons.commit.template;
  try {const saved=localStorage.getItem("gem5-classroom-draft-v1");if(saved)initial=(await request("/api/validate",JSON.parse(saved))).experiment;}catch{}
  const wanted=location.hash.startsWith("#model=")?location.hash.slice(7):initial.lesson;
  const id=Object.hasOwn(info.lessons,wanted)?wanted:initial.lesson, cached=drafts[id];
  const base=cached?.doc?.lesson===id && cached.doc.parameters && cached.doc.sweep?cached.doc:id===initial.lesson?initial:info.lessons[id].template;
  adopt(base,cached?.mode==="json"?cached.raw:null);setView("work");$("load-status").hidden=true;
  const dialog=$("engine-detail");$("engine").onclick=()=>{$("engine-message").textContent="";dialog.showModal();};
  $("close-engine").onclick=()=>dialog.close();
  dialog.addEventListener("click",event=>{
    if(event.target!==dialog)return;const r=dialog.getBoundingClientRect();
    if(event.clientX<r.left || event.clientX>r.right || event.clientY<r.top || event.clientY>r.bottom)dialog.close();
  });
  $("engine-form").onsubmit=e=>{e.preventDefault();findEngine($("engine-input").value.trim());};$("rediscover").onclick=()=>findEngine("");
  $("nav-search").oninput=e=>{libraryQuery[view]=e.target.value;library();};
  $("toggle-nav").onclick=drawer;$("close-nav").onclick=()=>clearDrawer();$("nav-backdrop").onclick=()=>clearDrawer();
  mobile.addEventListener("change",()=>clearDrawer(false));
  document.addEventListener("keydown",event=>{
    if(!$("library").classList.contains("expanded"))return;
    if(event.key==="Escape"){event.preventDefault();clearDrawer();return;}
    if(event.key!=="Tab")return;
    const items=[...$("library").querySelectorAll("button:not(:disabled),input,summary")].filter(n=>n.getClientRects().length);
    if(!items.length)return;
    if(event.shiftKey && document.activeElement===items[0]){event.preventDefault();items.at(-1).focus();}
    else if(!event.shiftKey && document.activeElement===items.at(-1)){event.preventDefault();items[0].focus();}
  });
  $("work-view").onclick=()=>openLesson(doc.lesson,true);
  $("reports-view").onclick=async()=>{try{await listRuns();await openRun(runs.some(r=>r.id===viewing)?viewing:activeId || runs[0]?.id || null,true);}catch(e){feedback(e.message);}};
  $("add-axis").onclick=()=>{
    const k=current().fields.find(n=>!Object.hasOwn(doc.sweep,n));if(!k)return;
    doc.sweep[k]=[doc.parameters[k]];renderAxes();renderFields();bump();$("axis-key-"+k).focus();
  };
  $("json-tab").onclick=()=>{if(mode==="json")return;pane("json");$("json-box").value=JSON.stringify(doc,null,2);queueValidation();};
  $("json-box").oninput=queueValidation;
  $("form-tab").onclick=async()=>{
    if(mode==="form")return;clearTimeout(validationTimer);const checked=await checkJson(++editorSerial);
    if(checked){adopt(checked.experiment);route("#model="+doc.lesson);}else $("json-box").focus();
  };
  tabKeys($("form-tab").parentNode);
  $("validate").onclick=()=>{clearTimeout(validationTimer);checkJson(++editorSerial,true);};
  $("import").onclick=()=>$("json-file").click();
  $("json-file").onchange=async e=>{
    try{
      const file=e.target.files[0];if(!file)return;if(file.size>65536)throw Error("فایل JSON باید کوچک‌تر از ۶۴ کیلوبایت باشد.");
      let value;try{value=JSON.parse(await file.text());}catch{throw Error("این فایل، JSON معتبر نیست.");}
      const result=await request("/api/validate",value);remember();adopt(result.experiment);
      route("#model="+doc.lesson);feedback("مدل از فایل بارگذاری شد.",true);
    }catch(err){feedback(err.message);}finally{e.target.value="";}
  };
  $("export").onclick=async()=>{try{downloadJson((await validated()).experiment);}catch(e){feedback(e.message);}};
  $("run").onclick=async()=>{
    if(pending)return;pending=true;bump(false);
    try{
      feedback("");const result=await validated();doc=result.experiment;remember();
      const entry=await request("/api/run",doc);activeId=entry.id;await openRun(entry.id,true);await listRuns();
    }catch(e){if(view==="work")feedback(e.message);else $("result-message").textContent=e.message;}
    finally{pending=false;bump(false);}
  };
  $("reuse").onclick=()=>{
    if(!seen)return;remember();const experiment=copy(seen.experiment);adopt(experiment);setView("work");route("#model="+doc.lesson);
    $("lesson-title").focus({preventScroll:true});window.scrollTo(0,0);
  };
  $("refresh").onclick=async()=>{
    const b=$("refresh");b.disabled=true;
    try{await listRuns();if(!viewing && runs.length)await openRun(runs[0].id,true,false);else if(viewing)await loadRun(viewing);}
    catch(e){$("result-message").textContent=e.message;}finally{b.disabled=false;}
  };
  await listRuns();await followAddress(false);window.addEventListener("hashchange",()=>followAddress());setInterval(tick,1100);
}
init().catch(e=>{const box=$("load-status");box.hidden=false;box.setAttribute("role","alert");box.textContent=e.message;});

