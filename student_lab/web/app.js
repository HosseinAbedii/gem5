"use strict";
const $ = id => document.getElementById(id);
const number = new Intl.NumberFormat(numberLocale, {maximumFractionDigits: 6});
const format = value => value == null ? "—" : number.format(value);
const shortNumber = new Intl.NumberFormat(numberLocale,{maximumSignificantDigits:4});
const compactValue = value => value == null || Number.isInteger(value) ? format(value) : shortNumber.format(value);
const digits = value => String(value).replace(/[۰-۹]/g, c => String("۰۱۲۳۴۵۶۷۸۹".indexOf(c)))
  .replace(/[٠-٩]/g, c => String("٠١٢٣٤٥٦٧٨٩".indexOf(c))).replace(/٫/g, ".");
const searchable = value => digits(value).toLowerCase().replace(/ي/g,"ی").replace(/ك/g,"ک").replace(/[\u064B-\u065F\u200C\s_-]/g,"");
const copy = value => JSON.parse(JSON.stringify(value));
const titles = {queued:translateUI("در صف"), running:translateUI("در حال اجرا"), complete:translateUI("تکمیل شد"), failed:translateUI("خطا"), cancelled:translateUI("متوقف شد"), interrupted:translateUI("ناتمام"), unreadable:translateUI("خوانده نشد")};
const live = status => status === "running" || status === "queued";
const groups = Object.fromEntries(Object.entries({
  "راه‌اندازی":"terminal", "حافظه و کش":"layers", "پردازنده و خط لوله":"chip",
  "پردازش موازی":"nodes", "توان و مساحت":"power"
}).map(([label, glyph]) => [translateUI(label), glyph]));
const mobile = matchMedia("(max-width:900px)");
let info, doc, mode = "form", view = "work", runs = [], activeId = null, viewing = null, seen = null;
let pending = false, polling = false, historySerial = 0, resultSerial = 0, editorSerial = 0, validationTimer;
let dataTab = "chart", libraryQuery = {work:"",runs:""};
const expandedGroups = new Map();
let drafts = {};
const record = value => value !== null && typeof value === "object" && !Array.isArray(value);
try {
  const saved = JSON.parse(localStorage.getItem("gem5-model-drafts"));
  if (record(saved)) drafts = saved;
} catch {}
function savedDraft(id) {
  const draft = drafts[id], model = info.lessons[id], value = draft?.doc;
  if (value?.version !== 1 || value.lesson !== id || !record(value.parameters) || !record(value.sweep)) return null;
  if (Object.keys(value.parameters).some(k=>!model.fields.includes(k)) ||
      Object.entries(value.sweep).some(([k, values])=>!model.fields.includes(k) || !Array.isArray(values))) return null;
  if (value.processors && (!record(value.processors) || Object.values(value.processors).some(p=>
    !record(p) || !record(p.parameters) || !record(p.native) || !Array.isArray(p.counters)))) return null;
  return draft;
}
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
  const a = el("a", title, cls); a.href = localizedURL(href); if (glyph) a.prepend(icon(glyph)); return a;
}
async function request(path, data) {
  const options = data === undefined ? {} : {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)};
  let response;
  try { response = await fetch(localizedURL(path), options); }
  catch { throw Error(translateUI("ارتباط با آزمایشگاه قطع شده است. اتصال را بررسی کنید و دوباره تلاش کنید.")); }
  let out;
  try { out = await response.json(); }
  catch { throw Error(translateUI("پاسخ آزمایشگاه خوانده نشد. دوباره تلاش کنید.")); }
  if (!response.ok) throw Error(out.error || translateUI("درخواست انجام نشد."));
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
  if (!doc || siteTourPreview) return;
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
  $("nav-title").textContent = models ? translateUI("کتابخانهٔ مدل‌ها") : translateUI("تاریخچهٔ اجراها");
  $("mobile-nav-label").textContent = models ? translateUI("انتخاب مدل آموزشی") : translateUI("انتخاب اجرای ثبت‌شده");
  $("nav-icon").replaceChildren(icon(models ? "book" : "history"));
  $("nav-search").value = libraryQuery[view];
  $("nav-search").placeholder = models ? translateUI("جست‌وجوی مدل‌ها") : translateUI("جست‌وجوی اجراها");
  $("nav-search").setAttribute("aria-label", models ? translateUI("جست‌وجوی مدل یا پارامتر") : translateUI("جست‌وجوی اجرا یا وضعیت"));
  clearDrawer(false); library();
}
function clearDrawer(restoreFocus = true) {
  const side = $("library");
  const wasOpen = side.classList.contains("expanded");
  side.classList.remove("expanded"); side.setAttribute("role","complementary"); side.removeAttribute("aria-modal");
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
function resetLibrarySearch() {
  libraryQuery[view] = "";
  $("nav-search").value = "";
  library();
  $("nav-search").focus();
}
function library() {
  if (!info || !doc) return;
  const q = searchable(libraryQuery[view]);
  if (view === "runs") {
    const host = $("history"); host.replaceChildren();
    const matches = runs.filter(r => searchable([info.lessons[r.lesson]?.title,r.lesson,r.id,titles[r.status],stamp(r.created)].join(" ")).includes(q));
    $("nav-count").textContent = format(matches.length) + translateUI(" اجرای ثبت‌شده");
    if (!matches.length) {
      host.append(el("p",q ? translateUI("اجرایی با این جست‌وجو پیدا نشد.") : translateUI("هنوز اجرایی ثبت نشده است."),"empty"));
      if(q)host.append(button(translateUI("پاک کردن جست‌وجو"),resetLibrarySearch,"text-btn"));
    }
    for (const r of matches) {
      const b = button(info.lessons[r.lesson]?.title || r.lesson || r.id, () => openRun(r.id,true), "history-item" + (r.id === viewing ? " current":""));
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
  $("nav-count").textContent = format(hits) + (query ? translateUI(" مدل پیدا شد") : translateUI(" مدل آموزشی"));
  if (!hits) host.append(el("p",translateUI("مدلی با این واژه پیدا نشد."),"empty"),button(translateUI("پاک کردن جست‌وجو"),resetLibrarySearch,"text-btn"));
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
function stamp(iso) {return new Date(iso).toLocaleString(numberLocale,{month:"short",day:"numeric",hour:"2-digit",minute:"2-digit"});}
function valueError(k, value) {
  const f = info.fields[k];
  if(k==="cpu" && profileFor(value,doc))return "";
  if (f.options) return Object.hasOwn(f.options,String(value)) ? "" : translateUI("یکی از گزینه‌ها را انتخاب کنید.");
  if (!Number.isFinite(value)) return translateUI("یک مقدار عددی وارد کنید.");
  if (k !== "cell_um2" && !Number.isInteger(value)) return translateUI("یک عدد صحیح وارد کنید.");
  if (value < f.min || value > f.max) return translateUI("مقدار باید بین ") + format(f.min) + translateUI(" و ") + format(f.max) + translateUI(" باشد.");
  return "";
}
function axisError(k, values) {
  if (!values.length) return translateUI("دست‌کم یک مقدار برای مقایسه وارد کنید.");
  const invalid = values.map(v=>valueError(k,v)).find(Boolean);
  if (invalid) return invalid;
  return new Set(values).size !== values.length ? translateUI("مقدار تکراری را حذف کنید.") : "";
}
function mark(control, errorBox, message) {
  control.setAttribute("aria-invalid",String(Boolean(message)));
  errorBox.hidden = !message; errorBox.textContent = message;
}
function formSummary() {
  let total = 1, error = "";
  for (const [k,v] of Object.entries(formExperiment().parameters)) error ||= valueError(k,v);
  for (const [k,values] of Object.entries(doc.sweep)) { total *= values.length; error ||= axisError(k,values); }
  const l3Sizes=doc.sweep.l3_kib??[doc.parameters.l3_kib??0];
  const families=(doc.sweep.cpu??[doc.parameters.cpu]).map(cpu=>cpuFamily(cpu,doc));
  if(families.includes("noncaching") && families.some(f=>f!=="noncaching") && l3Sizes.some(n=>n>0)){
    error ||= translateUI("برای استفاده از L3 یک پردازندهٔ دارای کش انتخاب کنید.");
  }
  if(Object.keys(doc.sweep).some(k=>k.startsWith("l3_") && k!=="l3_kib") && !l3Sizes.some(n=>n>0)){
    error ||= translateUI("برای مقایسهٔ تنظیمات داخلی L3، دست‌کم یک ظرفیت روشن انتخاب کنید.");
  }
  if (total > 72) error = translateUI("حداکثر ۷۲ حالت در هر آزمایش مجاز است.");
  return {total,error};
}
let jsonState = {count:null,error:""};
function bump(save = true) {
  if (!doc) return;
  const summary = mode === "form" ? formSummary() : {total:jsonState.count,error:jsonState.error};
  const known = summary.total != null && !summary.error;
  $("count").textContent = known ? format(summary.total)+translateUI(" حالت برای اجرا") : summary.error ? translateUI("تنظیمات نیاز به اصلاح دارد") : translateUI("در حال بررسی JSON…");
  const rubyUnavailable = (mode==="json"?jsonExperiment?.lesson:doc.lesson)==="coherence" && info.engine.ruby_garnet===false;
  $("run-hint").textContent = rubyUnavailable ? translateUI("برای این کارگاه، یک ساخت RISC-V با MI_example، Garnet و ProtocolTrace را متصل کنید.") : !info.engine.ready ? translateUI("اتصال شبیه‌ساز را از بالای صفحه تنظیم کنید.") : activeId ? translateUI("یک آزمایش در حال اجراست.") :
    summary.error || (doc.lesson === "energy" ? translateUI("دو اجرای gem5 برای هر حالت انرژی") : translateUI("اجرا روی همین رایانه"));
  $("run").disabled = pending || Boolean(activeId) || rubyUnavailable || !info.engine.ready || !known;
  $("run-label").textContent = pending ? translateUI("در حال ارسال…") : activeId ? translateUI("اجرا در جریان است") : translateUI("اجرای آزمایش");
  const count = Object.keys(doc.sweep).length;
  $("fix-input").hidden=!summary.error;
  $("view-edit-map").hidden=Boolean(summary.error);
  $("add-axis").disabled = count>=3 || !currentFields().some(k=>!Object.hasOwn(doc.sweep,k) && (k!=="cpu" || processorOptions(current(),doc).length>1));
  const checking = mode === "json" && jsonState.pending === true;
  $("architecture-view").setAttribute("aria-busy", String(checking));
  $("architecture-view").inert = checking;
  if (checking && jsonExperiment) processorControls();
  else updateArchitecture();
  if (save) remember();
}
function renderFields(reset = false) {
  const host = $("fields"), open = new Set(Array.from(host.querySelectorAll("details[open]"), e=>e.dataset.group));
  const rendered = host.children.length > 0;
  const order = [translateUI("خط لولهٔ Minor"),translateUI("خط لولهٔ O3"),translateUI("مدل مساحت"),translateUI("کش و حافظه"),translateUI("پردازنده"),translateUI("بار کاری")];
  const l3Group=info.fields.l3_kib.group;
  if(doc.lesson==="l3"){
    order.unshift(l3Group);
    order.push(info.fields.dram_type.group);
  }else order.push(l3Group);
  const buckets = new Map();
  for (const k of currentFields().filter(key=>key!=="cpu")) {
    const group = info.fields[k].group;
    if (!buckets.has(group)) buckets.set(group,[]); buckets.get(group).push(k);
  }
  host.replaceChildren();
  const keys = [...buckets.keys()].sort((a,b)=>order.indexOf(a)-order.indexOf(b));
  keys.forEach((g,index)=>{
    const det = el("details"); det.dataset.group = g; det.open = reset || !rendered ? index === 0 : open.has(g);
    const summary = el("summary"); summary.append(icon(g.includes(translateUI("کش"))?"layers":g.includes(translateUI("خط")) || g === translateUI("پردازنده")?"chip":"sliders"),el("span",g),icon("chevron","fold"));
    det.append(summary);
    if(g===l3Group)det.append(el("p",translateUI("ظرفیت «خاموش» مسیر L2 به RAM را انتخاب می‌کند. با یک ظرفیت غیرصفر، تعداد راه‌ها، تأخیر، MSHR و سیاست جایگزینی روی L3 مشترک اعمال می‌شوند."),"hint"));
    const grid = el("div",null,"field-grid"); det.append(grid);
    for (const k of buckets.get(g)) {
      const f = info.fields[k], label = el("label"), title = el("span",f.label,"field-title");
      if (f.unit) { const u = el("bdi",f.unit,"unit"); u.dir = "ltr"; title.append(u); }
      let input;
      const presets=profileFields(doc), values=presets.map(p=>p[k] ?? doc.parameters[k]);
      const allPinned=presets.length>0 && presets.every(p=>Object.hasOwn(p,k));
      const shown=allPinned ? values[0] : doc.parameters[k];
      if (f.options) input = selectField(f,shown);
      else {
        input = el("input"); input.type = "text"; input.inputMode = k === "cell_um2" ? "decimal":"numeric";
        input.dir = "ltr"; input.value = shown ?? "";
      }
      label.dataset.field = k;
      input.id = "field-"+k; label.htmlFor = input.id; input.disabled = Object.hasOwn(doc.sweep,k);
      if (input.disabled) title.append(el("small",translateUI("در مقایسه"),"swept"));
      else if(allPinned) {
        input.disabled=true;const different=new Set(values).size>1;
        if(different){if(f.options)input.add(new Option(translateUI("طبق هر پردازنده"),"",true,true));else {input.value="";input.placeholder=translateUI("طبق هر پردازنده");}}
        title.append(el("small",translateUI("از مدل پردازنده"),"swept"));
      }else if(presets.some(p=>Object.hasOwn(p,k)))title.append(el("small",translateUI("برای مدل‌های بدون مقدار ذخیره‌شده"),"swept"));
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
    row.dataset.field=k;
    const keys = currentFields().filter(n=>(n!=="cpu" || processorOptions(current(),doc).length>1) && (n===k || !Object.hasOwn(doc.sweep,n)));
    const select = selectField({options:Object.fromEntries(keys.map(n=>[n,info.fields[n].label]))},k);
    const parameter = el("label",null,"axis-parameter"); parameter.append(el("span",translateUI("پارامتر مقایسه"),"input-caption"),select);
    select.id = "axis-key-"+k;
    select.onchange = () => {
      doc.sweep = Object.fromEntries(Object.entries(doc.sweep).map(([name,v])=>name === k ? [select.value,[doc.parameters[select.value]]] : [name,v]));
      renderAxes(); renderFields(); bump(); $("axis-key-"+select.value).focus();
    };
    const entry = el("div",null,"axis-entry"), error = el("span",null,"input-error");
    error.id = "axis-error-"+k;
    let control;
    if(k==="cpu") {
      control=button(translateUI("انتخاب پردازنده‌های مقایسه"),()=>{const first=$("cpu-controls").querySelector("input");if(first)first.focus();},"soft","chip");
      entry.append(control);
    } else if (f.options) {
      control = el("div",null,"axis-values"); control.setAttribute("role","group");
      const caption = el("span",translateUI("مقدارهای مقایسه"),"input-caption"); caption.id = "axis-label-"+k;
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
      const caption = el("label",translateUI("مقدارها با فاصله یا ویرگول"),"input-caption"); caption.htmlFor = control.id;
      control.oninput = () => {
        const raw = digits(control.value).trim();
        doc.sweep[k] = raw ? raw.split(/[,،;؛\s]+/).filter(Boolean).map(Number) : [];
        mark(control,error,axisError(k,doc.sweep[k])); feedback(""); bump();
      };
      entry.append(caption,control);
    }
    control.setAttribute("aria-describedby",error.id); mark(control,error,axisError(k,values));
    const remove = button("",()=>{delete doc.sweep[k]; renderAxes(); renderFields(); bump(); $("add-axis").focus();},"remove-axis","erase");
    remove.title = translateUI("حذف محور ")+f.label; remove.setAttribute("aria-label",remove.title);
    row.append(parameter,entry,remove,error); host.append(row);
  }
  if (!Object.keys(doc.sweep).length) host.append(el("p",translateUI("آزمایش با یک مجموعهٔ ثابت از پارامترها اجرا می‌شود."),"hint"));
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
  resetArchitecture();
  doc = copy(normalized);
  doc.parameters = {...current().template.parameters, ...doc.parameters};
  $("crumb").textContent = current().group;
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
  if (doc?.lesson !== id || siteTourPreview) {
    const cached = savedDraft(id);
    adopt(cached?.doc ?? info.lessons[id].template, cached?.mode === "json" ? cached.raw : null);
  }
  setView("work"); if (writeRoute) route("#model="+id);
  if (focus) { $("lesson-title").focus({preventScroll:true}); window.scrollTo(0,0); }
}
function parseEditor() {
  try {return JSON.parse($("json-box").value);}
  catch {throw Error(translateUI("JSON خوانده نشد. ویرگول‌ها، کوتیشن‌ها و نوشتن عددها با رقم لاتین را بررسی کنید."));}
}
async function validated() { return request("/api/validate",mode === "json" ? parseEditor() : formExperiment()); }
async function checkJson(serial, announce = false) {
  const raw = $("json-box").value;
  try {
    const result = await validated();
    if (serial !== editorSerial || mode !== "json" || raw !== $("json-box").value) return null;
    jsonExperiment = result.experiment;
    jsonState = {count:result.count,error:""}; $("json-box").setAttribute("aria-invalid","false");
    $("json-message").textContent = translateUI("JSON معتبر است. ")+format(result.count)+translateUI(" حالت.");
    if (announce) feedback(translateUI("مدل بررسی شد."),true);
    bump(); return result;
  } catch (e) {
    if (serial !== editorSerial || mode !== "json") return null;
    jsonExperiment = null;
    jsonState = {count:null,error:e.message}; $("json-box").setAttribute("aria-invalid","true");
    $("json-message").textContent = e.message; bump(); return null;
  }
}
function queueValidation() {
  clearTimeout(validationTimer); const serial = ++editorSerial;
  jsonState = {count:null,error:"",pending:true};
  $("json-box").removeAttribute("aria-invalid");
  $("json-message").textContent = translateUI("در حال بررسی…"); feedback(""); bump();
  validationTimer = setTimeout(()=>checkJson(serial),300);
}
function downloadJson(value, filename) {
  const objectURL = URL.createObjectURL(new Blob([JSON.stringify(value,null,2)+"\n"],{type:"application/json"}));
  const a = link("",objectURL); a.download = filename ?? value.lesson+".json"; a.click(); setTimeout(()=>URL.revokeObjectURL(objectURL),1000);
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
  $("result-lesson").textContent = translateUI("نتایج اجراها"); $("results-title").textContent = translateUI("نتایج آزمایش");
  $("reuse").hidden = true; $("result-message").textContent = "";
  const box = el("div",null,"no-runs"); box.append(icon("chart"),el("h2",translateUI("هنوز اجرایی ثبت نشده است")),
    el("p",translateUI("پس از اجرای یک مدل، نمودارها و گزارش PDF آن اینجا در دسترس خواهند بود.")),
    button(translateUI("رفتن به میز آزمایش"),()=>openLesson(doc.lesson,true),"soft","sliders")); $("result-body").replaceChildren(box);
}
function measurementTable(data, keys, raw, file, lesson) {
  const wrap = el("div",null,"tablewrap"); wrap.tabIndex = 0; wrap.setAttribute("role","region");
  const caption = raw ? translateUI("داده‌ها و فایل‌های هر حالت") : translateUI("سایر شمارنده‌های gem5"); wrap.setAttribute("aria-label",caption);
  const table = el("table"); table.setAttribute("aria-label",caption);
  const head = el("thead"), cols = el("tr"), body = el("tbody");
  for (const text of [translateUI("حالت"),...keys.map(k=>resultMetric(data,k).join(" ").trim()),...(raw ? [translateUI("فایل‌های خام")] : [])]) {
    const th = el("th",text); th.scope = "col"; cols.append(th);
  }
  head.append(cols);
  for (const row of data.rows) {
    const tr = el("tr"), name = el("th", null, "measurement-case"); name.scope = "row";
    const config = Object.entries(row.settings).map(([k,v])=>
      [info.fields[k].label,settingLabel(k,v,data.experiment),info.fields[k].unit].filter(v=>v!=="" && v!=null).join(" ")).join(" / ");
    const rowName=row.parameters.processor_name && !Object.hasOwn(row.settings,"cpu") ? " · "+row.parameters.processor_name : "";
    name.append(el("span", format(row.case)+rowName, "measurement-case-name"));
    if (config) name.append(el("span", config, "measurement-case-settings"));
    tr.append(name);
    for (const k of keys) tr.append(el("td",format(row.metrics[k])));
    if (raw) {
      const td = el("td"), path = "case-"+String(row.case).padStart(3,"0")+"/";
      td.append(link(translateUI("آمار"),file(path+"stats.txt")),link(translateUI("پیکربندی"),file(path+"config.ini")),link(translateUI("لاگ"),file(path+"run.log")));
      if (lesson==="coherence") td.append(link("ProtocolTrace",file(path+"protocol.trace.gz?download")));
      if (lesson==="energy") td.append(link(translateUI("آمار انرژی"),file(path+"energy/stats.txt")));
      tr.append(td);
    }
    body.append(tr);
  }
  table.append(head,body); wrap.append(table); return wrap;
}
function focusSection(heading) {
  heading.scrollIntoView({block:"start"});
  heading.focus({preventScroll:true});
}
function paintResults(state, data, experiment) {
  const main = $("result-body"), content = el("div",null,"result-content"); main.replaceChildren(content);
  $("result-message").textContent = "";
  const model = info.lessons[state.lesson]; $("results-title").textContent = model.title;
  $("result-lesson").textContent = translateUI("نتایج آزمایش · ")+stamp(state.created); $("reuse").hidden = false;
  const base = "/api/runs/"+state.id, file = name=>base+"/files/"+name;
  if (state.status !== "complete") {
    const line = el("div",null,"run-state"); line.append(statusTag(state.status)); content.append(line);
    if (live(state.status)) {
      if (state.id === activeId) {
        const cancel = button(translateUI("توقف اجرا"),async()=>{
          cancel.disabled = true;
          try { await request(base+"/cancel",{}); $("result-message").textContent = translateUI("درخواست توقف ارسال شد."); }
          catch (e) { $("result-message").textContent = e.message; cancel.disabled = false; }
        },"soft"); line.append(cancel);
      }
    } else {
      content.append(el("pre",state.message,"failure"),link(translateUI("دریافت فایل‌های این اجرا"),base+"/bundle.zip","download-link","archive"));
    }
    content.append(runTimeline(state,experiment));updateRunClock();
    return;
  }
  const scope = data.workload === "parallel_roi" ? translateUI("حلقهٔ مشترک هسته‌ها") : data.workload === "roi" ? translateUI("حلقهٔ اصلی"):translateUI("کل برنامه");
  const meta = el("div",null,"subtle-split"); meta.append(statusTag(state.status),el("span","gem5 "+data.version,"result-meta"));
  const downloads = el("div",null,"downloads");
  downloads.append(link(translateUI("دریافت گزارش PDF"),file("report.pdf")+"?download","pdf","download"),
    link(translateUI("جدول CSV"),file("measurements.csv")+"?download","download-link","grid"),
    link(translateUI("مدل JSON"),file("experiment.json")+"?download","download-link","braces"),
    link(translateUI("همهٔ فایل‌ها (ZIP)"),base+"/bundle.zip","download-link","archive"));
  content.append(meta,downloads,el("p",format(data.rows.length)+translateUI(" حالت · بازهٔ اندازه‌گیری ")+scope,"result-meta"));
  if (data.observation) content.append(el("p",data.observation,"notice"));
  const kpis = el("div",null,"kpis");
  for (const key of model.metrics.slice(0,3)) {
    const vals = data.rows.map(row=>row.metrics[key]).filter(Number.isFinite), stat = el("div",null,"kpi");
    const [label,unit] = resultMetric(data,key); stat.append(el("span",label+(unit ? " ("+unit+")":"")));
    const lo = vals.length ? Math.min(...vals) : null, hi = vals.length ? Math.max(...vals) : null;
    const amount=el("strong",lo === hi ? compactValue(lo) : compactValue(lo)+translateUI(" تا ")+compactValue(hi));
    amount.title=lo === hi ? format(lo) : format(lo)+translateUI(" تا ")+format(hi);
    stat.append(amount);
    if(vals.length>1){
      const range=svgPiece("svg",{viewBox:"0 0 120 12",preserveAspectRatio:"none",class:"metric-range","aria-hidden":"true"});
      range.append(svgPiece("line",{x1:2,x2:118,y1:6,y2:6}));
      for(const value of new Set(vals)){
        const x=lo===hi?60:2+116*(value-lo)/(hi-lo);
        range.append(svgPiece("line",{x1:x,x2:x,y1:2,y2:10,class:"range-mark"}));
      }
      stat.append(range);
    }
    if (data.rows.length > 1) stat.append(el("small",lo === hi ? translateUI("در حالت‌های اندازه‌گیری‌شده") : translateUI("کمینه تا بیشینه")));
    kpis.append(stat);
  }
  const architecture = architectureResult(state,data);
  const {panel:comparison, selectTarget} = compareRuns(state,data);
  const jumps = el("nav",null,"result-jumps");
  jumps.setAttribute("aria-label",translateUI("رفتن به بخش‌های نتیجه"));
  for (const [section,label,glyph] of [
    [architecture,"نقشهٔ معماری","nodes"],
    [comparison,"مقایسهٔ حالت‌ها","compare"]
  ]) {
    const heading = section.querySelector("h2");
    heading.tabIndex = -1;
    jumps.append(button(translateUI(label),()=>focusSection(heading),"soft",glyph));
  }
  const measurements=el("figure",null,"measurement-summary");
  measurements.append(kpis);
  if(kpis.querySelector(".metric-range")) measurements.append(el("figcaption",translateUI("هر خط کوتاه، جای یک مقدار ثبت‌شده را بین کمینه و بیشینه نشان می‌دهد.")));
  content.append(jumps,measurements);
  const tabs = el("div",null,"result-tabs"); tabs.setAttribute("role","tablist"); tabs.setAttribute("aria-label",translateUI("نمایش نتایج"));
  const chartTab = button(translateUI("نمودار"),()=>switchTab("chart")), tableTab = button(translateUI("جدول و فایل‌های خام"),()=>switchTab("table"));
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
  const displayed=[...model.metrics,...Object.keys(data.metric_definitions ?? {})];
  const other = [...new Set(data.rows.flatMap(row=>Object.keys(row.metrics)))].filter(k=>!displayed.includes(k) && resultMetric(data,k));
  chartPane.append(chartStudio(data,[...new Set([...displayed,...other])],(id,axis)=>{
    const picker=architecture.querySelector("#structure-result-case");
    const field=architecture.querySelector("#structure-result-field");
    if(axis && [...field.options].some(option=>option.value===axis))field.value=axis;
    picker.value=id;picker.dispatchEvent(new Event("change"));
  }, id=>{
    selectTarget(id);
    focusSection(comparison.querySelector("h2"));
  }));
  content.append(architecture,comparison);
  if(data.rows.some(row=>row.parameters.processor_id))content.append(resultProfiles(data));
  tablePane.append(measurementTable(data,displayed,true,file,state.lesson));

  if (other.length) {
    const details = el("details",null,"extras"), s = el("summary",translateUI("شمارنده‌های بیشتر")); s.append(icon("chevron","fold"));
    details.append(s,measurementTable(data,other,false,file,state.lesson)); tablePane.append(details);
  }
  const method=el("details",null,"extras result-method");
  method.append(el("summary",translateUI("روش اندازه‌گیری و بازتولید")));
  const methodList=el("ul");
  for(const note of data.method ?? []) methodList.append(el("li",note));
  const signature=el("code",data.guest_sha256);signature.dir="ltr";
  method.append(methodList,el("strong",translateUI("اثر انگشت برنامهٔ مهمان  /  SHA-256")),signature,
    link(translateUI("داده‌های کامل اجرا (JSON)"),file("result.json")+"?download","text-btn","braces"));
  content.append(method);
  if(state.events?.length)content.append(runTimeline(state,experiment));
  switchTab(dataTab);
}
async function loadRun(id) {
  const serial = ++resultSerial;
  try {
    const value = await request("/api/runs/"+id);
    if (serial !== resultSerial || id !== viewing || view !== "runs") return;
    $("result-message").replaceChildren();
    const previous = seen?.state;
    if (!previous || previous.id !== id || previous.status !== value.state.status ||
        previous.done !== value.state.done || previous.message !== value.state.message || previous.phase_at !== value.state.phase_at) paintResults(value.state,value.result,value.experiment);
    seen = value;
  } catch(e) {
    if (serial !== resultSerial || id !== viewing || view !== "runs") return;
    if (!seen) $("results-title").textContent=translateUI("نتیجهٔ اجرا خوانده نشد");
    const box=$("result-message");
    const retry=button(translateUI("تلاش دوباره"), async()=>{
      retry.disabled=true;
      await loadRun(id);
      if (view==="runs" && viewing===id && document.activeElement===document.body)
        (box.querySelector("button") ?? $("results-title")).focus({preventScroll:true});
    },"soft","history");
    box.replaceChildren(el("span",e.message),retry);
  }
}
async function openRun(id, writeRoute = false, focus = true) {
  const wasSame = id && viewing === id && seen?.state.id === id;
  if (!wasSame) { seen = null; dataTab = "chart"; }
  viewing = id; setView("runs");
  if (writeRoute) route(id ? "#run="+id : "#runs");
  if (!id) {
    emptyResults();
    if (focus) { $("results-title").focus({preventScroll:true}); window.scrollTo(0,0); }
    return;
  }
  if (!wasSame) {
    $("results-title").textContent=translateUI("در حال خواندن نتیجه…"); $("reuse").hidden=true;
    $("result-lesson").textContent=translateUI("نتایج اجراها"); $("result-body").replaceChildren(); $("result-message").textContent="";
  }
  if (focus) { $("results-title").focus({preventScroll:true}); window.scrollTo(0,0); }
  await loadRun(id);
}
async function tick() {
  updateRunClock();
  if (polling || (!activeId && !live(seen?.state?.status))) return;
  polling = true;
  try {
    await listRuns();
    if (view === "runs" && viewing && (!seen || live(seen.state.status))) await loadRun(viewing);
    if (view === "work" && !activeId && live(seen?.state.status)) seen = null;
  } catch(e) { if(view === "runs") $("result-message").textContent=e.message; }
  finally { polling = false; }
}


function tabKeys(list) {
  list.addEventListener("keydown",event=>{
    const tabs=[...list.querySelectorAll('[role="tab"]')], i=tabs.indexOf(event.target); if(i<0)return;
    const direction = getComputedStyle(list).direction === "rtl" ? -1 : 1;
    const dest = {
      Home:0, End:tabs.length-1,
      ArrowLeft:(i + tabs.length - direction) % tabs.length,
      ArrowRight:(i + tabs.length + direction) % tabs.length
    };
    if(!Object.hasOwn(dest,event.key))return;
    event.preventDefault(); const next=tabs[dest[event.key]]; next.focus();next.click();
  });
}
function paintEngine(engine) {
  info.engine=engine;
  const label=engine.ready?translateUI("شبیه‌ساز متصل"):translateUI("اتصال شبیه‌ساز");
  $("engine-label").textContent=label;
  $("engine-compact").textContent=engine.ready?translateUI("متصل"):translateUI("اتصال");
  $("engine").setAttribute("aria-label",label);
  $("engine").classList.toggle("ready",engine.ready);
  $("engine-state").textContent=engine.ready?"gem5 "+engine.version+" · RISC-V":translateUI("مسیر نصب gem5 را مشخص کنید.");
  $("engine-path").textContent=engine.ready?engine.path:"";
}
async function findEngine(path) {
  const box=$("engine-message"), controls=$("engine-form").querySelectorAll("button");
  box.classList.remove("good");box.textContent=translateUI("در حال بررسی نصب…");controls.forEach(b=>b.disabled=true);
  try {
    paintEngine(await request("/api/engine",{path}));
    box.classList.add("good");box.textContent=translateUI("اتصال برقرار شد و مسیر برای دفعات بعد ذخیره شد.");bump(false);
  }catch(e){box.textContent=e.message;}finally{controls.forEach(b=>b.disabled=false);}
}
async function followAddress(focus=true) {
  const hash=location.hash;
  // The initial workbench is interactive while the run history loads.
  if(!focus && view==="work" && (!hash || hash==="#model="+doc.lesson))return;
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
  const id=Object.hasOwn(info.lessons,wanted)?wanted:initial.lesson, cached=savedDraft(id);
  const base=cached?.doc ?? (id===initial.lesson?initial:info.lessons[id].template);
  adopt(base,cached?.mode==="json"?cached.raw:null);setView("work");$("load-status").hidden=true;
  watchArchitecture();
  const dialog=$("engine-detail");$("engine").onclick=()=>{$("engine-message").textContent="";dialog.showModal();};
  $("close-engine").onclick=()=>dialog.close();
  dialog.addEventListener("click",event=>{
    if(event.target!==dialog)return;const r=dialog.getBoundingClientRect();
    if(event.clientX<r.left || event.clientX>r.right || event.clientY<r.top || event.clientY>r.bottom)dialog.close();
  });
  $("engine-form").onsubmit=e=>{e.preventDefault();findEngine($("engine-input").value.trim());};$("rediscover").onclick=()=>findEngine("");
  $("nav-search").oninput=e=>{libraryQuery[view]=e.target.value;library();};
  $("toggle-nav").onclick=drawer;$("close-nav").onclick=()=>clearDrawer();$("nav-backdrop").onclick=()=>clearDrawer();
  mobile.addEventListener("change",()=>{
    if(mobile.matches && $("library").contains(document.activeElement)) $("toggle-nav").focus();
    else if(!mobile.matches && document.activeElement===$("close-nav")) $("nav-search").focus();
    clearDrawer(false);
  });
  document.addEventListener("keydown",event=>{
    if(!$("library").classList.contains("expanded"))return;
    if(event.key==="Escape"){event.preventDefault();clearDrawer();return;}
    if(event.key!=="Tab")return;
    const items=[...$("library").querySelectorAll("button:not(:disabled),input,summary")].filter(node=>{
      const closed=node.closest("details:not([open])");
      return (!closed || node===closed.querySelector("summary")) && node.getClientRects().length>0;
    });
    if(!items.length)return;
    if(event.shiftKey && document.activeElement===items[0]){event.preventDefault();items.at(-1).focus();}
    else if(!event.shiftKey && document.activeElement===items.at(-1)){event.preventDefault();items[0].focus();}
  });
  $("go-to-setup").onclick=()=>focusSection($("setup-title"));
  $("fix-input").onclick=()=>{
    const invalid=$("form-pane").querySelector('[aria-invalid="true"]:not(:disabled)');
    const field=mode==="json" ? $("json-box") : invalid?.querySelector("input,button,select") ??
      invalid ?? $("axes").querySelector("select") ?? $("form-tab");
    const details=field.closest("details");
    if(details) details.open=true;
    field.focus({preventScroll:true});
    field.scrollIntoView({block:"center"});
  };
  $("work-view").onclick=()=>openLesson(doc.lesson,true);
  $("reports-view").onclick=async()=>{try{await listRuns();await openRun(runs.some(r=>r.id===viewing)?viewing:activeId || runs[0]?.id || null,true);}catch(e){
    if(view==="runs") $("result-message").textContent=e.message;
    else feedback(e.message);
  }};
  $("add-axis").onclick=()=>{
    const k=currentFields().find(n=>!Object.hasOwn(doc.sweep,n) && (n!=="cpu" || processorOptions(current(),doc).length>1));if(!k)return;
    doc.sweep[k]=[doc.parameters[k]];renderAxes();renderFields();bump();$("axis-key-"+k).focus();
  };
  $("json-tab").onclick=()=>{
    if(mode==="json") return;
    const experiment=formExperiment();
    jsonExperiment=formSummary().error ? null : experiment;
    pane("json"); $("json-box").value=JSON.stringify(experiment,null,2); queueValidation();
  };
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
      const file=e.target.files[0];if(!file)return;if(file.size>65536)throw Error(translateUI("فایل JSON باید کوچک‌تر از ۶۴ کیلوبایت باشد."));
      let value;try{value=JSON.parse(await file.text());}catch{throw Error(translateUI("این فایل، JSON معتبر نیست."));}
      const result=await request("/api/validate",value);remember();adopt(result.experiment);
      route("#model="+doc.lesson);feedback(translateUI("مدل از فایل بارگذاری شد."),true);
    }catch(err){feedback(err.message);}finally{e.target.value="";}
  };
  $("export").onclick=async()=>{try{downloadJson((await validated()).experiment);}catch(e){feedback(e.message);}};
  $("run").onclick=async()=>{
    if(pending)return;pending=true;bump(false);
    try{
      feedback("");
      const submitted=doc, result=await validated();
      const entry=await request("/api/run",result.experiment);activeId=entry.id;
      if(view==="work" && doc===submitted) await openRun(entry.id,true);
      await listRuns();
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
  try {
    await listRuns();await followAddress(false);
  } catch(e) {
    await followAddress(false);
    if(view==="runs") {
      if (!$("result-message").textContent) $("result-message").textContent=e.message;
    } else feedback(e.message);
  }
  window.addEventListener("hashchange",()=>followAddress());setInterval(tick,1100);
  initLearningTour();
}
document.querySelector(".skip").addEventListener("click",event=>{
  event.preventDefault();
  $("main").scrollIntoView({block:"start"});
  $("main").focus({preventScroll:true});
});
init().catch(e=>{const box=$("load-status");box.hidden=false;box.setAttribute("role","alert");box.replaceChildren(el("span",e.message),button(translateUI("تلاش دوباره"),()=>location.reload(),"soft","history"));});
